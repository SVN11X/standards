#!/usr/bin/env python3
"""Automatic cross-repo learning capture hook for Claude Code and Antigravity.

Runs on PostToolUse, PostToolUseFailure (Bash / PowerShell / run_command) and Stop:
- Marks delegation activity in model_gate when orchestrate.py delegate / execute.py /
  plan_autopilot.py runs so direct edits after delegation are not nudged again.
- Captures high-signal failing command patterns (standard.py check errors, missing modules,
  test failures, executor errors) into ~/.standards/learnings.sqlite automatically.
- On a prompt (called by route_prompt.py), keeps what the owner says about a bad result.
- On Stop, closes what is resolved and runs learnings.py harvest incrementally over ~/.standards/runs and cache misses.

Always fails open and exits 0 so it never slows or blocks a session.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

DELEGATION_CMD = re.compile(
    r"\b(?:orchestrate\.py\s+delegate|execute\.py|plan_autopilot\.py|opencode\s+run)\b",
    re.IGNORECASE,
)

ERROR_SIGNATURES: tuple[tuple[re.Pattern, str, str, str], ...] = (
    (re.compile(r"\bModuleNotFoundError:\s*No module named ['\"]?([A-Za-z0-9_.-]+)['\"]?"),
     "error-pattern", "Missing Python module: {g1}", "scripts/"),
    (re.compile(r"\bPermissionError:\s*\[Errno 13\]\s*Permission denied:\s*['\"]?([^\r\n'\"]+)", re.IGNORECASE),
     "error-pattern", "Sandbox or filesystem permission error", "scripts/"),
    (re.compile(r"^ERROR\s+(.{8,140})$", re.MULTILINE),
     "rule", "Standard check error: {g1}", "scripts/standard.py"),
    (re.compile(r"\b(opencode|ollama|colibri)\b[^\n]{0,80}\b(timeout|timed out|refused|unavailable|rate limit|429)\b", re.IGNORECASE),
     "model-routing", "Executor issue ({g1}): {g2}", "settings/orchestration.yml"),
    (re.compile(r"\bMCP\b[^\n]{0,80}\b(error|failed|not found|disconnected|timeout)\b", re.IGNORECASE),
     "mcp", "MCP server failure: {g1}", "settings/mcp/catalog.yml"),
    (re.compile(r"\b(npm|pnpm|pytest|ruff|eslint|tsc)\b[^\n]{0,60}\b(ERR!|FAILED|error TS\d+)\b", re.IGNORECASE),
     "error-pattern", "Tool failure ({g1}): {g2}", "profiles/"),
)


def _scripts_dir() -> Path | None:
    candidates = [HOOKS_DIR.parent / "scripts"]
    for env_key in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT"):
        root = os.environ.get(env_key)
        if root:
            candidates.append(Path(root) / "skills" / "repo-setup" / "standard" / "scripts")
    return next((p for p in candidates if (p / "learnings.py").is_file()), None)


def _load_learnings():
    scripts = _scripts_dir()
    if scripts is None:
        return None
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        import learnings
        return learnings
    except Exception:  # noqa: BLE001
        return None


def _repo_name(cwd: Path) -> str:
    try:
        cur = cwd.resolve()
    except OSError:
        cur = cwd
    for candidate in (cur, *cur.parents):
        if (candidate / ".git").exists():
            return candidate.name
    return cur.name or "unknown"


def _extract_command_and_result(data: dict) -> tuple[str, str, int | None]:
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    command = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
    resp = data.get("tool_response")
    if resp is None:
        # A failed command reaches PostToolUseFailure, with its text in "error" and "Exit code N" on the first line.
        resp = data.get("toolResult") or data.get("result") or data.get("error") or ""
    exit_code: int | None = None
    output = ""
    if isinstance(resp, dict):
        for key in ("exitCode", "exit_code", "returncode", "code"):
            val = resp.get(key)
            if isinstance(val, int):
                exit_code = val
                break
        parts = [str(resp.get(k) or "") for k in ("stdout", "stderr", "output", "error", "message")]
        output = "\n".join(p for p in parts if p)
    elif isinstance(resp, str):
        output = resp
        match = re.search(r"Command exited with code (\d+)|\AExit code (\d+)", output)
        if match:
            exit_code = int(match.group(1) or match.group(2))
    return command, output, exit_code


def on_bash_post(
    command: str,
    output: str,
    exit_code: int | None,
    cwd: Path,
    session: str = "",
    client: str = "claude",
) -> int:
    """Update delegation state and capture high-signal command failure patterns. Returns count captured."""
    if os.environ.get("STANDARDS_AUTO_LEARN") == "0":
        return 0
    if command and DELEGATION_CMD.search(command):
        try:
            import model_gate
            model_gate.mark_delegated(session or f"{client}-{_repo_name(cwd)}", cwd)
        except Exception:  # noqa: BLE001
            pass

    if exit_code == 0 or not output:
        return 0
    if exit_code is None and not re.search(r"\b(Traceback|ERROR|FAILED|PermissionError|ModuleNotFoundError)\b", output):
        return 0

    learnings = _load_learnings()
    if learnings is None:
        return 0

    repo = _repo_name(cwd)
    captured = 0
    for pattern, category, title_tmpl, target in ERROR_SIGNATURES:
        match = pattern.search(output)
        if not match:
            continue
        groups = match.groups()
        title = title_tmpl.format(
            g1=(groups[0].strip()[:90] if len(groups) >= 1 and groups[0] else ""),
            g2=(groups[1].strip()[:60] if len(groups) >= 2 and groups[1] else ""),
        )
        detail = f"Command `{command[:140]}` failed in {repo}: {' '.join(match.group(0).split())[:240]}"
        if learnings.record_safe(
            category=category,
            title=title,
            detail=detail,
            repo=repo,
            client=client,
            target=target,
            evidence=f"cmd:{command[:80]}",
        ):
            captured += 1
            break
    return captured


# What the owner says when a result is not good enough. Narrow on purpose: only words that judge a result.
COMPLAINTS = re.compile(
    r"\b(?:se ve[n]? (?:muy )?(?:fe[oa]s?|mal|horribles?|feos?|viej[oa]s?|barat[oa]s?|recargad[oa]s?)"
    r"|(?:no me gusta|no me gustó|no me convence)"
    r"|(?:parecen?|parece hech[oa]|cread[oa]s?|hech[oa]s?) (?:cread[oa]s? |hech[oa]s? )?(?:de|por|para) (?:un )?(?:novatos?|principiantes?|amateurs?)"
    r"|(?:qued[oó]|est[aá]|sali[oó]) (?:muy )?(?:mal|fe[oa]|horrible|peor)"
    r"|(?:sigue|siguen) (?:sin|mal|igual|fallando)"
    r"|(?:ya te|te) (?:lo )?(?:dije|hab[ií]a dicho|ped[ií])"
    r"|otra vez (?:lo mismo|el mismo)|muy textos[oa]"
    r"|(?:looks?|it's|is) (?:ugly|awful|amateur(?:ish)?|cheap)|i (?:don't|do not) like|still (?:broken|wrong)|i (?:already )?told you)\b",
    re.IGNORECASE)


def on_prompt(prompt: str, cwd: Path, client: str = "claude") -> bool:
    """Keep what the owner said about a result, in their words, on this machine. One item for each different complaint."""
    if os.environ.get("STANDARDS_AUTO_LEARN") == "0" or not prompt or "<pasted_content" in prompt:
        return False
    sentence = next((s.strip() for s in re.split(r"[\n.!?]+", prompt) if COMPLAINTS.search(s)), None)
    learnings = _load_learnings() if sentence else None
    if learnings is None:
        return False
    repo = _repo_name(cwd)
    return learnings.record_safe(category="owner-feedback", title=f"{repo}: {sentence[:180]}",
                                 detail=f"The owner said in {repo}: {' '.join(prompt.split())[:500]}",
                                 repo=repo, client=client, target="skills/", evidence="prompt") is not None


def on_router_decision(decision: dict, client: str = "claude") -> int:
    """Capture missing MCP servers, missing capability providers, or recipe gaps from a router decision."""
    if os.environ.get("STANDARDS_AUTO_LEARN") == "0" or not isinstance(decision, dict):
        return 0
    learnings = _load_learnings()
    if learnings is None:
        return 0
    repo = str((decision.get("repository") or {}).get("name") or "unknown")
    captured = 0
    for cap in decision.get("capabilities") or []:
        if cap.get("provider") is None and cap.get("requirement"):
            req = str(cap["requirement"])
            is_mcp = "mcp config" in req.lower() or "mcp" in str(cap.get("capability") or "").lower()
            category = "mcp" if is_mcp else "workflow"
            target = "settings/mcp/catalog.yml" if is_mcp else "settings/recipes.yml"
            title = f"Missing capability provider for {cap.get('capability')}"
            detail = f"Router had no available provider for {cap.get('capability')} in {repo}. Requirement: {req}"
            if learnings.record_safe(
                category=category,
                title=title,
                detail=detail,
                repo=repo,
                client=client,
                target=target,
                evidence=f"router:{cap.get('capability')}",
            ):
                captured += 1
    if decision.get("intent") == "work" and not decision.get("recipe"):
        signals = ", ".join(sorted({str(s.get("id")) for s in decision.get("signals") or [] if s.get("id")})[:6])
        if signals:
            title = f"No router recipe matched signals ({signals})"
            detail = f"Work request in {repo} with signals [{signals}] matched no recipe in settings/recipes.yml."
            if learnings.record_safe(
                category="workflow",
                title=title,
                detail=detail,
                repo=repo,
                client=client,
                target="settings/recipes.yml",
                evidence=f"signals:{signals}",
            ):
                captured += 1
    return captured


def on_stop(cwd: Path, session: str = "", client: str = "claude") -> int:
    """Run incremental harvest over delegation runs and cache misses when a session stops."""
    if os.environ.get("STANDARDS_AUTO_LEARN") == "0":
        return 0
    learnings = _load_learnings()
    if learnings is None:
        return 0
    try:
        res = learnings.harvest(cwd=cwd, client=client)
        learnings.close_resolved(cwd if (cwd / "base" / "base.yml").is_file() else None)
        return int(res.get("captured") or 0)
    except Exception:  # noqa: BLE001
        return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    mode = args[0] if args else "bash"
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    cwd = Path(data.get("cwd") or os.getcwd())
    session = str(data.get("session_id") or "")
    try:
        if mode == "stop":
            on_stop(cwd=cwd, session=session, client="claude")
        else:
            command, output, exit_code = _extract_command_and_result(data)
            on_bash_post(command, output, exit_code, cwd=cwd, session=session, client="claude")
    except Exception:  # noqa: BLE001 (never break hook execution)
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
