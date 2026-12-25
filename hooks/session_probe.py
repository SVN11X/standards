#!/usr/bin/env python3
"""SessionStart hook: tell the session which executors this machine has, in about a second.

It only looks: is OpenCode on the PATH, does the local Ollama answer, how many free model checks are still
fresh, the cost mode, and the privacy class of this folder. It installs nothing and never blocks the session.
The hook itself connects to nothing remote. In the background it may start scripts/free_models.py, which reads
one official page when a free model check is about to expire (STANDARDS_NO_RENEW=1 turns it off). Detection is not delegation: the session still runs orchestrate.py route
and orchestrate.py delegate, which do the work and verify it.
"""
import datetime as dt
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import autopilot  # noqa: E402


def orchestrate_path() -> Path | None:
    candidates = []
    root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if root:
        candidates.append(Path(root) / "skills" / "repo-setup" / "standard" / "scripts" / "orchestrate.py")
    candidates.append(Path(__file__).resolve().parents[1] / "scripts" / "orchestrate.py")
    return next((path for path in candidates if path.is_file()), None)


def ollama_up(host: str = "127.0.0.1", port: int = 11434) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def fresh_count(entries: list, script: Path | None) -> int:
    """Free model checks recent enough to count, by the limit of settings/orchestration.yml."""
    days = 30
    try:
        import yaml
        settings = (script or Path(__file__)).resolve().parents[1] / "settings" / "orchestration.yml"
        days = yaml.safe_load(settings.read_text(encoding="utf-8"))["limits"]["free_recheck_days"]
    except Exception:  # noqa: BLE001 (the hook never breaks a session)
        pass
    count = 0
    for item in entries:
        try:
            count += bool(item.get("id")) and (dt.date.today() - dt.date.fromisoformat(str(item.get("checked")))).days <= days
        except (AttributeError, ValueError):
            pass
    return count


def owner_facts(repo: Path, script: Path | None = None) -> tuple[str, int, str]:
    path = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards") / "local.yml"
    if not path.exists():
        return "not set (default personal-private)", 0, "not set (default existing-subscription)"
    try:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001 (the hook never breaks a session)
        return "unknown", 0, "unknown"
    target = str(repo).replace("\\", "/").lower()
    best = ""
    for entry in data.get("folders") or []:
        pattern = str(entry.get("path", "")).replace("\\", "/").lower().rstrip("/*")
        if target.startswith(pattern) and len(pattern) > len(best):
            best = pattern
            cls = entry.get("class")
    return ((cls if best else "not set (default personal-private)"), fresh_count(data.get("free_models") or [], script),
            str(data.get("cost_mode") or "not set (default existing-subscription)"))


def start_detached(command: list[str]) -> None:
    flags = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "DETACHED_PROCESS", 0)}
             if os.name == "nt" else {"start_new_session": True})
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)


def renew_free_models(script: Path | None) -> None:
    """Start the renewal of the free model checks in the background. It decides itself whether one is due."""
    target = script.with_name("free_models.py") if script else None
    home = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards")
    if os.environ.get("STANDARDS_NO_RENEW") or target is None or not target.is_file() or not (home / "local.yml").is_file():
        return
    try:
        start_detached([sys.executable, str(target), "renew", "--if-due"])
    except OSError:
        pass


def recover(script: Path | None) -> None:
    """Start the user's supervisor once, in the background, so a plan whose process died resumes without a command.
    STANDARDS_NO_SUPERVISOR=1 turns it off. The hook never waits for it."""
    target = script.with_name("supervisor.py") if script else None
    if os.environ.get("STANDARDS_NO_SUPERVISOR") or target is None or not target.is_file():
        return
    start_detached([sys.executable, str(target), "once"])


def is_standards_source(root: Path) -> bool:
    return (root / "base" / "base.yml").is_file() and (root / "profiles").is_dir()


def follows_standard(root: Path) -> bool:
    """True for a repository with .standard.yml, or for the standard's own source (base/base.yml and profiles/)."""
    return (root / ".standard.yml").is_file() or is_standards_source(root)


def context(cwd: Path, client: str = "claude") -> str | None:
    root = autopilot.repository_root(cwd)
    if root is None or not follows_standard(root):
        return None
    script = orchestrate_path()
    recover(script)
    renew_free_models(script)
    privacy, free, cost = owner_facts(root, script)
    parts = [f"OpenCode {'found' if shutil.which('opencode') else 'not installed'}",
             f"Ollama {'answering' if ollama_up() else 'off'}",
             f"free models checked by the owner: {free}", f"privacy of this folder: {privacy}", f"cost mode: {cost}"]
    command = f'python "{script}"' if script else "python <standard>/scripts/orchestrate.py"
    text = ("Executors on this machine: " + ", ".join(parts) + ". "
            "Use a program without AI first for search, lint, tests and hashes. Before handing a task to another model, run "
            f"`{command} route <task-type> --repo . --files <n> --risk <green|yellow|red>` and, when it names opencode or "
            f"ollama, `{command} delegate ...`. That command checks the diff, the protected files and the tests itself. "
            f"`{command} route --all --repo .` lists who does each task type here and why. A blocked task is reduced or goes "
            "to the owner, never to a paid model. Never treat an executor's own summary as evidence."
            "\nAuto-orchestration (automatic, immediate, no asking): on every work request in both Claude Code and "
            "Antigravity, run parallel agents and local AI through the orchestrator from start to finish without asking "
            f"permission. Start with `{command} route --all --repo .` and `{command} parallel`, launch independent "
            "subagents in parallel (`repo-scout`, `delegate-runner`, `item-worker`, "
            f"up to {autopilot.parallel_limit()} at once), delegate every "
            f"eligible local or free task with `{command} delegate` or `execute.py`, and close with tests and local "
            "cross-model review (`review.py`).")
    try:
        import model_gate
        live = model_gate.live_route_summary(root, client=client)
        if live:
            text += "\n" + live
    except Exception:  # noqa: BLE001 (fail open, the session must start)
        pass
    learnings_script = script.with_name("learnings.py") if script and script.with_name("learnings.py").is_file() else None
    if learnings_script is not None:
        try:
            if str(learnings_script.parent) not in sys.path:
                sys.path.insert(0, str(learnings_script.parent))
            import learnings
            if is_standards_source(root):
                digest = learnings.standards_startup_digest(limit=5, script_path=learnings_script)
                if digest:
                    text += "\n" + digest
            else:
                warnings = learnings.repo_warnings(root.name, limit=3)
                if warnings:
                    text += "\n" + warnings
                text += (
                    "\nCross-repo learning: when you fix a recurring error, missing MCP, library gap or repetitive task "
                    f'worth sharing across repos, record it with `python "{learnings_script}" record --category '
                    '<model-routing|error-pattern|mcp|workflow|library|rule> --title "<title>" --detail "<detail>" '
                    f'--repo "{root.name}" --client {client}`.'
                )
        except Exception:  # noqa: BLE001 (fail open, the session must start)
            pass
    if client == "claude":
        handoff_script = script.with_name("handoff.py") if script and script.with_name("handoff.py").is_file() else None
        handoff_cmd = f'python "{handoff_script}"' if handoff_script else "python <standard>/scripts/handoff.py"
        text += (
            "\nAntigravity handoff: Claude Code leads and Antigravity obeys assigned tasks. Queue tasks for "
            "Antigravity automatically without asking using "
            f'`{handoff_cmd} add --repo . --title "<title>" --task "<details>" --verify "<check>"` and tell the owner '
            'to type "continuar con las tareas asignadas" in Antigravity. Never invoke agy directly.'
        )
        if handoff_script is not None:
            try:
                sys.path.insert(0, str(handoff_script.parent))
                import handoff
                incoming = handoff.summary_line(root, assigned_to="claude-code")
                if incoming:
                    text += "\n" + incoming
                status_line = handoff.claude_status_line(root)
                if status_line:
                    text += "\n" + status_line
            except Exception:  # noqa: BLE001 (fail open, the session must start)
                pass
    return text


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):  # UTF-8 from Claude Code. A Windows pipe reads cp1252 and PowerShell adds a BOM
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    try:
        text = context(Path(data.get("cwd") or os.getcwd()))
    except Exception:  # noqa: BLE001 (fail open, the session must start)
        text = None
    try:
        import style
        text = "\n\n".join(t for t in (text, style.startup_lines(str(data.get("session_id") or ""))) if t) or None
    except Exception:  # noqa: BLE001
        pass
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
