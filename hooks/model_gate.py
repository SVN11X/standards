#!/usr/bin/env python3
"""PreToolUse hook that enforces model tier routing in Claude Code and Antigravity.

Two mechanical checks keep flagship models (Opus / Neon) from burning tokens on work that
belongs to cheaper subagents or free/local executors:

1. Subagent gate (Agent/Task in Claude Code, invoke_subagent in Antigravity): gives a generic
   subagent without a model haiku or sonnet in Claude Code, and blocks the other generic subagents that silently inherit the main flagship model, and names the exact
   cheaper agent (repo-scout, delegate-runner, standard-runner, item-worker) or model tier.
2. Direct edit gate (Write/Edit/MultiEdit in Claude Code, write/edit tools in Antigravity):
   when the repository routes docs-small or edit-small to a free or local executor
   (OpenCode, Colibri or Ollama), prompts delegation once per (repo, task-type) window
   with the exact delegate command, then allows retries so a failed delegation or
   yellow/red change never deadlocks.

Every block records a deduplicated model-routing learning in ~/.standards/learnings.sqlite.
Set STANDARDS_MODEL_GATE=0 to disable.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent

HAIKU_AGENTS = frozenset({"repo-scout", "delegate-runner", "standard-runner"})
SONNET_AGENTS = frozenset({"item-worker", "ci-fixer", "content-auditor", "web-tester", "desktop-tester"})
OPUS_ALLOWED_AGENTS = frozenset({"deep-reviewer"})
AG_SPECIALIST_AGENTS = frozenset({"deep-reviewer", "image-generator"})
AG_CHEAP_MODELS = frozenset({"flash_lite", "flash", "pro"})

DOCS_SUFFIXES = frozenset({".md", ".txt", ".rst", ".adoc", ".json", ".jsonl", ".yml", ".yaml", ".csv"})
PROTECTED_BASENAMES = frozenset({
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", ".standard.yml", "CHANGELOG.md", "preferences.md",
})
PROTECTED_REL_PREFIXES = (
    ".github/workflows/", ".specify/", "docs/goals.md", "docs/improvement-plan.md",
    ".git/", ".standards/",
)

LOOKUP_WORDS = re.compile(
    r"\b(search|find|grep|lookup|investigat\w*|explor\w*|read|inspect|where|which|module|busca\w*|investiga\w*|revisa\w*|lee|explora\w*)\b",
    re.IGNORECASE,
)
DELEGATE_WORDS = re.compile(
    r"\b(opencode|ollama|colibri|delegate|delega\w*|summari[sz]\w*|classif\w*|resum\w*|clasific\w*)\b",
    re.IGNORECASE,
)
CHECK_WORDS = re.compile(
    r"\b(test|lint|build|check|selftest|migrate|standard\.py|verifica\w*|pruebas)\b",
    re.IGNORECASE,
)

DELEGATE_WINDOW_S = 1200
REMINDER_WINDOW_S = 600


def _scripts_dir() -> Path | None:
    candidates = [HOOKS_DIR.parent / "scripts"]
    for env_key in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT"):
        root = os.environ.get(env_key)
        if root:
            candidates.append(Path(root) / "skills" / "repo-setup" / "standard" / "scripts")
    return next((p for p in candidates if (p / "orchestrate.py").is_file()), None)


def _load_module(name: str):
    scripts = _scripts_dir()
    if scripts is None or not (scripts / f"{name}.py").is_file():
        return None
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        return __import__(name)
    except Exception:  # noqa: BLE001 (hooks always fail open)
        return None


def _repository_root(start: Path) -> Path | None:
    try:
        cur = start.resolve()
    except OSError:
        cur = start
    if cur.is_file():
        cur = cur.parent
    for candidate in (cur, *cur.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def _safe_key(text: str) -> str:
    return re.sub(r"[^\w-]", "", text or "session")[:64] or "session"


def _state_paths(session: str) -> list[Path]:
    filename = f"{_safe_key(session)}.json"
    base = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards")
    return [base / "gate-state" / filename, Path(tempfile.gettempdir()) / "standards-gate-state" / filename]


def _read_state(session: str) -> dict:
    for path in _state_paths(session):
        try:
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except (OSError, ValueError):
            continue
    return {}


def _write_state(session: str, state: dict) -> bool:
    for path in _state_paths(session):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(state), encoding="utf-8")
            os.replace(tmp, path)
            return True
        except OSError:
            continue
    return False


def mark_delegated(session: str, repo_root: Path | None = None) -> None:
    """Record that this session actively used orchestrate.py / delegate-runner."""
    if not session:
        return
    state = _read_state(session)
    state["delegated_at"] = time.time()
    if repo_root is not None:
        state["delegated_repo"] = str(repo_root)
    _write_state(session, state)


def _record_learning(title: str, detail: str, repo: str, client: str, target: str = "hooks/model_gate.py",
                     evidence: str | None = None) -> None:
    learnings = _load_module("learnings")
    if learnings is None:
        return
    learnings.record_safe(
        category="model-routing",
        title=title,
        detail=detail,
        repo=repo,
        client=client,
        target=target,
        evidence=evidence,
    )


def ollama_answering(host: str = "127.0.0.1", port: int = 11434, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def live_capabilities(conf: dict | None = None) -> dict | None:
    """Cached capabilities refreshed with a fast live Ollama check when Ollama was off or uncached."""
    orch = _load_module("orchestrate")
    if orch is None:
        return None
    conf = conf or orch.policy()
    caps = orch.cached_capabilities(max_age_s=86400)
    ollama_cfg = (conf.get("executors") or {}).get("ollama") or {}
    if caps is None:
        opencode = shutil.which("opencode")
        caps = {
            "opencode": {"path": opencode, "models": []},
            "ollama": orch.detect_ollama(ollama_cfg, timeout=0.6) if ollama_answering() else {"up": False, "models": []},
            "colibri": {"up": False, "models": []},
        }
        return caps
    cached_ollama = caps.get("ollama") or {}
    if not cached_ollama.get("up") and ollama_answering():
        fresh = orch.detect_ollama(ollama_cfg, timeout=0.6)
        if fresh.get("up"):
            caps = {**caps, "ollama": fresh}
    return caps


def live_route_summary(repo: Path, client: str = "claude") -> str | None:
    """Compact one-line summary of active model routes for SessionStart and UserPromptSubmit."""
    orch = _load_module("orchestrate")
    if orch is None:
        return None
    try:
        conf = orch.policy()
        local = orch.local_config()
        caps = live_capabilities(conf)
        if caps is None:
            return None
        picks: list[str] = []
        for task in ("docs-small", "edit-small", "classify", "summarize-short"):
            dec = orch.route(task, repo, conf=conf, local=local, caps=caps)
            ex = dec.get("executor")
            model = dec.get("model")
            if ex in ("opencode", "ollama", "colibri"):
                picks.append(f"{task}={ex}/{model or 'default'}")
        picks.append("search/lint/test=tools")
        tiers = (
            "Subagents: repo-scout/delegate-runner/standard-runner (flash), item-worker (pro); never inherit main model in self/research."
            if client == "antigravity"
            else "Subagents: repo-scout/delegate-runner/standard-runner (haiku), item-worker (sonnet); never inherit Opus in generic subagents."
        )
        return "Live model routes here: " + ", ".join(picks) + ". " + tiers
    except Exception:  # noqa: BLE001 (never block startup or prompts)
        return None


def _suggest_agent(prompt: str, client: str) -> str:
    if DELEGATE_WORDS.search(prompt):
        return "delegate-runner"
    if CHECK_WORDS.search(prompt) and not LOOKUP_WORDS.search(prompt):
        return "standard-runner"
    if LOOKUP_WORDS.search(prompt):
        return "repo-scout"
    return "item-worker"


def lighter_agent_input(tool_input: dict) -> dict | None:
    """The same Agent call with a cheaper model, for a generic subagent that names none. None when the gate decides."""
    name = str(tool_input.get("subagent_type") or tool_input.get("type") or "").strip()
    if (os.environ.get("STANDARDS_MODEL_GATE") == "0" or name == "fork" or str(tool_input.get("model") or "").strip()
            or name.removeprefix("standards:") in HAIKU_AGENTS | SONNET_AGENTS | OPUS_ALLOWED_AGENTS):
        return None
    prompt = f"{tool_input.get('description') or ''} {tool_input.get('prompt') or ''}"
    cheap = name in ("web-fetch", "Explore") or _suggest_agent(prompt, "claude") in HAIKU_AGENTS
    return {**tool_input, "model": "haiku" if cheap else "sonnet"}


def check_subagent_claude(tool_input: dict, cwd: Path, session: str = "") -> str | None:
    """Return a deny reason if a Claude Code Agent/Task call inherits Opus unnecessarily."""
    if os.environ.get("STANDARDS_MODEL_GATE") == "0":
        return None
    subagent_type = str(tool_input.get("subagent_type") or tool_input.get("type") or "").strip().removeprefix("standards:")
    model = str(tool_input.get("model") or "").strip().lower()
    prompt = f"{tool_input.get('description') or ''} {tool_input.get('prompt') or ''}"
    root = _repository_root(cwd)
    repo_name = root.name if root else cwd.name

    if subagent_type in OPUS_ALLOWED_AGENTS:
        return None
    if subagent_type in HAIKU_AGENTS | SONNET_AGENTS:
        if "opus" in model:
            _record_learning(
                title=f"Subagent {subagent_type} overridden to opus",
                detail=f"Claude Code passed model={model} to {subagent_type}, overriding its cheaper tier.",
                repo=repo_name,
                client="claude",
                evidence=f"Agent:{subagent_type}:{model}",
            )
            return (
                f"Model routing gate: subagent '{subagent_type}' already pins its own cheaper model tier. "
                f"Remove model='{model}' so it does not burn Opus tokens."
            )
        return None

    if model and any(tag in model for tag in ("haiku", "sonnet", "flash")):
        return None

    suggested = _suggest_agent(prompt, "claude")
    tier = "haiku" if suggested in HAIKU_AGENTS else "sonnet"
    label = subagent_type or "unnamed"
    _record_learning(
        title=f"Generic subagent ({label}) attempted to inherit main model",
        detail=f"Claude Code launched {label} without a lighter model; redirected to {suggested} ({tier}).",
        repo=repo_name,
        client="claude",
        evidence=f"Agent:{label}:{model or 'inherit'}",
    )
    return (
        f"Model routing gate: subagent '{label}' with model '{model or 'inherit'}' would inherit the main flagship model. "
        f"Use subagent_type='{suggested}' ({tier}) or pass explicit model='haiku' / model='sonnet' instead. "
        "Reserve Opus for deep-reviewer only."
    )


def check_subagent_antigravity(args: dict, cwd: Path, session: str = "") -> str | None:
    """Return a deny reason if an Antigravity invoke_subagent call inherits Neon/Opus unnecessarily."""
    if os.environ.get("STANDARDS_MODEL_GATE") == "0":
        return None
    type_name = str(args.get("TypeName") or "").strip()
    model = str(args.get("Model") or "").strip().lower()
    prompt = f"{args.get('Role') or ''} {args.get('Prompt') or ''}"
    root = _repository_root(cwd)
    repo_name = root.name if root else cwd.name

    if type_name in AG_SPECIALIST_AGENTS:
        return None
    if type_name in HAIKU_AGENTS:
        if model == "inherit":
            _record_learning(
                title=f"Antigravity subagent {type_name} forced to inherit",
                detail=f"Antigravity passed Model=inherit to {type_name}, overriding its flash tier.",
                repo=repo_name,
                client="antigravity",
                evidence=f"invoke_subagent:{type_name}:inherit",
            )
            return (
                f"Model routing gate: '{type_name}' runs on 'flash'. Omit Model or pass Model='flash' "
                "instead of Model='inherit'."
            )
        return None
    if type_name in SONNET_AGENTS:
        if model == "inherit":
            _record_learning(
                title=f"Antigravity subagent {type_name} forced to inherit",
                detail=f"Antigravity passed Model=inherit to {type_name}, overriding its pro tier.",
                repo=repo_name,
                client="antigravity",
                evidence=f"invoke_subagent:{type_name}:inherit",
            )
            return (
                f"Model routing gate: '{type_name}' runs on 'pro'. Omit Model or pass Model='pro' "
                "instead of Model='inherit'."
            )
        return None

    if model in AG_CHEAP_MODELS:
        return None

    suggested = _suggest_agent(prompt, "antigravity")
    tier = "flash" if suggested in HAIKU_AGENTS else "pro"
    label = type_name or "self"
    _record_learning(
        title=f"Antigravity subagent ({label}) attempted to inherit main model",
        detail=f"Antigravity launched {label} with Model={model or 'inherit'}; redirected to {suggested} ({tier}).",
        repo=repo_name,
        client="antigravity",
        evidence=f"invoke_subagent:{label}:{model or 'inherit'}",
    )
    return (
        f"Model routing gate: invoke_subagent TypeName='{label}' with Model='{model or 'inherit'}' would inherit the main model. "
        f"Use TypeName='{suggested}' (omit Model) or pass explicit Model='flash' / 'flash_lite' / 'pro' instead. "
        "Reserve inherit for deep-reviewer only."
    )


def _is_in_worktree_or_artifact(path: Path, cwd: Path) -> bool:
    norm_cwd = str(cwd).replace("\\", "/").lower()
    norm_path = str(path).replace("\\", "/").lower()
    markers = ("/.claude/worktrees/", "/.standards/worktrees/", "/.gemini/antigravity-cli/brain/", "/antigravity-state/")
    return any(m in norm_cwd or m in norm_path for m in markers)


def _is_protected_rel(rel: str, name: str) -> bool:
    if name in PROTECTED_BASENAMES:
        return True
    low = rel.replace("\\", "/").lstrip("./")
    return any(low == pref.rstrip("/") or low.startswith(pref) for pref in PROTECTED_REL_PREFIXES)


def check_direct_edit(
    raw_path: str,
    cwd: Path,
    session: str = "",
    client: str = "claude",
    is_subagent: bool = False,
) -> str | None:
    """Nudge once before the main session directly edits a small file routed to OpenCode or Colibri.

    Ollama and the API only answer with text, so a route to them never asks for a delegated edit.
    """
    if os.environ.get("STANDARDS_MODEL_GATE") == "0" or is_subagent or not raw_path:
        return None
    target = Path(raw_path)
    if not target.is_absolute():
        target = cwd / target
    try:
        resolved = target.resolve()
    except OSError:
        resolved = target
    if _is_in_worktree_or_artifact(resolved, cwd):
        return None
    root = _repository_root(resolved)
    if root is None:
        return None
    try:
        rel = resolved.relative_to(root).as_posix()
    except ValueError:
        return None
    if _is_protected_rel(rel, resolved.name):
        return None

    task_type = "docs-small" if resolved.suffix.lower() in DOCS_SUFFIXES else "edit-small"
    orch = _load_module("orchestrate")
    if orch is None:
        return None
    try:
        conf = orch.policy()
        local = orch.local_config()
        caps = live_capabilities(conf)
        if caps is None:
            return None
        decision = orch.route(task_type, root, files=1, risk="green", conf=conf, local=local, caps=caps)
    except Exception:  # noqa: BLE001 (fail open on routing error)
        return None

    executor = decision.get("executor")
    if executor not in ("opencode", "colibri"):
        return None
    model = decision.get("model") or ""

    now = time.time()
    state = _read_state(session or f"{client}-{root.name}")
    if now - float(state.get("delegated_at") or 0) <= DELEGATE_WINDOW_S:
        return None
    reminded = state.get("reminded") if isinstance(state.get("reminded"), dict) else {}
    key = f"{root}|{task_type}"
    if now - float(reminded.get(key) or 0) <= REMINDER_WINDOW_S:
        return None

    reminded[key] = now
    state["reminded"] = reminded
    if not _write_state(session or f"{client}-{root.name}", state):
        # Never block if state cannot be persisted (would trap retries).
        return None

    scripts = _scripts_dir()
    orch_cmd = f'python "{scripts / "orchestrate.py"}"' if scripts else "python <standards>/scripts/orchestrate.py"
    model_flag = f" --model {model}" if model else ""
    _record_learning(
        title=f"Main session attempted direct {task_type} edit while {executor} was available",
        detail=f"{client} tried to edit {rel} directly in {root.name} while {task_type} routes to {executor}/{model or 'default'}.",
        repo=root.name,
        client=client,
        target="settings/orchestration.yml",
        evidence=f"direct-edit:{rel}:{executor}/{model}",
    )
    return (
        f"Model routing gate: `{task_type}` in {root.name} routes to `{executor}` (`{model or 'default'}`). "
        f"Delegate this edit via `delegate-runner` or run:\n"
        f"{orch_cmd} delegate {executor} --repo .{model_flag} --task \"<edit {rel}>\" --allow \"{rel}\"\n"
        "Retry this direct edit only if delegation failed, the change is yellow/red, or it must stay in the main session."
    )


def decide_claude(data: dict) -> dict | None:
    tool_name = str(data.get("tool_name") or "")
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    cwd = Path(data.get("cwd") or os.getcwd())
    session = str(data.get("session_id") or "")
    is_subagent = bool(data.get("agent_id") or data.get("parent_session_id"))

    reason = None
    if tool_name in ("Agent", "Task"):
        lighter = lighter_agent_input(tool_input)
        if lighter:
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": lighter}}
        reason = check_subagent_claude(tool_input, cwd=cwd, session=session)
    elif tool_name in ("Write", "Edit", "MultiEdit"):
        raw_path = str(tool_input.get("file_path") or tool_input.get("path") or "")
        reason = check_direct_edit(raw_path, cwd=cwd, session=session, client="claude", is_subagent=is_subagent)

    if not reason:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    decision = decide_claude(data)
    if decision:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
