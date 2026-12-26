#!/usr/bin/env python3
"""Antigravity lifecycle hook adapter for SVN11X/standards.

Translates Antigravity camelCase hook payloads (SessionStart, PreToolUse,
PostToolUse, PreInvocation, Stop) to the shared hook modules in this folder
without duplicating rules or changing Claude Code's hook contracts.

Usage: python hooks/antigravity_hook.py <session-start|pre-tool|post-tool|pre-invocation|reinject|stop|check>
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = Path(os.environ.get("PLUGIN_ROOT") or HOOKS_DIR.parent)

READ_TOOLS = {"view_file", "read_file"}
WRITE_TOOLS = {
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_file",
    "edit_file",
}
STOP_REASONS = {"NO_TOOL_CALL", "model_stop"}
MAX_HANDOFF_STALLS = 2


def _bootstrap_env() -> None:
    """Ensure sibling hook modules and bundled standard scripts are discoverable."""
    if str(HOOKS_DIR) not in sys.path:
        sys.path.insert(0, str(HOOKS_DIR))
    plugin_root = os.environ.get("PLUGIN_ROOT")
    if plugin_root:
        os.environ["CLAUDE_PLUGIN_ROOT"] = plugin_root
    else:
        os.environ.setdefault("CLAUDE_PLUGIN_ROOT", str(HOOKS_DIR.parent))


def resolve_cwd(data: dict) -> Path:
    cwd = data.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        return Path(cwd)
    workspaces = data.get("workspacePaths")
    if isinstance(workspaces, list):
        for entry in workspaces:
            if isinstance(entry, str) and entry.strip():
                return Path(entry)
    return Path(os.getcwd())


def raw_session_id(data: dict) -> str:
    return str(data.get("conversationId") or data.get("session_id") or "")


def shift_session_id(data: dict) -> str:
    raw = raw_session_id(data)
    if not raw:
        return ""
    return raw if raw.startswith("antigravity-") else f"antigravity-{raw}"


def _tool_call(data: dict) -> tuple[str, dict]:
    call = data.get("toolCall")
    if not isinstance(call, dict):
        return "", {}
    name = str(call.get("name") or "")
    args = call.get("args")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {}
    return name, args if isinstance(args, dict) else {}


def _extract_path(args: dict) -> str:
    for key in ("TargetFile", "AbsolutePath", "Path", "file_path", "notebook_path"):
        value = args.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _extract_write_content(args: dict) -> str:
    parts: list[str] = []
    for key in ("CodeContent", "ReplacementContent", "Content", "Replacement"):
        value = args.get(key)
        if isinstance(value, str) and value:
            parts.append(value)
    chunks = args.get("ReplacementChunks")
    if isinstance(chunks, list):
        for chunk in chunks:
            if isinstance(chunk, dict):
                text = chunk.get("ReplacementContent")
                if isinstance(text, str) and text:
                    parts.append(text)
    return "\n".join(parts)


def _state_dir() -> Path:
    base = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards")
    return base / "antigravity-state"


def _safe_session_key(session_key: str) -> str:
    return re.sub(r"[^\w-]", "", session_key or "session")[:64] or "session"


def _write_json_atomic(path: Path, payload: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def _handoff_marker_path(session_key: str) -> Path:
    return _state_dir() / f"handoff-{_safe_session_key(session_key)}.json"


def _set_handoff_marker(session_key: str, active: bool) -> None:
    path = _handoff_marker_path(session_key)
    if not active:
        path.unlink(missing_ok=True)
        return
    _write_json_atomic(path, {"active": True, "digest": "", "stalls": 0})


def _prompt_changed(session_key: str, text: str) -> bool:
    """Return True only when lastUserInput is non-empty and differs from the last seen for this session."""
    if not text.strip():
        return False
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    path = _state_dir() / f"prompt-{_safe_session_key(session_key)}.json"
    try:
        previous = json.loads(path.read_text(encoding="utf-8")).get("digest")
    except (OSError, ValueError, AttributeError):
        previous = None
    if previous == digest:
        return False
    _write_json_atomic(path, {"digest": digest})
    return True


def _scripts_dir() -> Path | None:
    import route_prompt
    return route_prompt.router_dir()


def handle_session_start(data: dict) -> dict:
    _bootstrap_env()
    cwd = resolve_cwd(data)
    session = shift_session_id(data)
    parts: list[str] = []
    try:
        import session_probe
        text = session_probe.context(cwd, client="antigravity")
        if text:
            parts.append(text)
    except Exception:  # noqa: BLE001 (fail open, the session must start)
        pass
    try:
        scripts = _scripts_dir()
        if scripts is not None and (scripts / "handoff.py").is_file():
            if str(scripts) not in sys.path:
                sys.path.insert(0, str(scripts))
            import handoff
            line = handoff.summary_line(cwd)
            if line:
                parts.append(line)
    except Exception:  # noqa: BLE001
        pass
    try:
        import style
        styled = style.startup_lines(session)
        if styled:
            parts.append(styled)
    except Exception:  # noqa: BLE001
        pass
    if not parts:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(parts)}}]}


def handle_pre_tool(data: dict) -> dict:
    _bootstrap_env()
    name, args = _tool_call(data)
    cwd = resolve_cwd(data)
    if name == "run_command":
        import guard
        import install_gate
        command = str(args.get("CommandLine") or args.get("command") or "")
        call = {"tool_input": {"command": command}, "cwd": str(cwd)}
        found = [d for d in (guard.decide(call), install_gate.decide(call)) if d]
        # Both hooks run. A denial of either one wins over a question of the other.
        decision = min(found, key=lambda d: d["hookSpecificOutput"].get("permissionDecision") != "deny", default=None)
        if not decision:
            return {"decision": "allow"}
        out = decision.get("hookSpecificOutput") or {}
        perm = out.get("permissionDecision")
        reason = out.get("permissionDecisionReason") or ""
        if perm == "deny":
            return {"decision": "deny", "reason": reason}
        if perm == "ask":
            return {"decision": "force_ask", "reason": reason}
        return {"decision": "allow"}
    if name == "invoke_subagent":
        import model_gate
        session = shift_session_id(data) or raw_session_id(data)
        reason = model_gate.check_subagent_antigravity(args, cwd=cwd, session=session)
        if reason:
            return {"decision": "deny", "reason": reason}
        return {"decision": "allow"}
    if name in WRITE_TOOLS:
        import guard
        import model_gate
        import secret_scan
        raw_path = _extract_path(args)
        path = Path(raw_path) if raw_path else Path("")
        sdd_reason = guard.sdd_write_guard(cwd, path) if raw_path else None
        if sdd_reason:
            return {"decision": "deny", "reason": sdd_reason}
        path_hits = secret_scan.scan_path(path) if raw_path else []
        if path_hits:
            return {
                "decision": "deny",
                "reason": f"{path.name or 'This path'} stores {', '.join(path_hits)} and must stay ignored outside git.",
            }
        if path.name == ".env.example" or (path.suffix and path.suffix.lower() in secret_scan.SKIP_SUFFIXES):
            return {"decision": "allow"}
        content = _extract_write_content(args)
        found = secret_scan.scan(content) if content else []
        if found:
            label = path.name or "This file"
            return {
                "decision": "deny",
                "reason": (
                    f"{label} would contain {', '.join(found)}. Remove it before writing and read it from "
                    "an environment variable or a secret store instead. If it was a real credential, "
                    "tell the owner to rotate it."
                ),
            }
        session = shift_session_id(data) or raw_session_id(data)
        gate_reason = model_gate.check_direct_edit(raw_path, cwd=cwd, session=session, client="antigravity")
        if gate_reason:
            return {"decision": "deny", "reason": gate_reason}
        return {"decision": "allow"}
    return {"decision": "allow"}


def handle_post_tool(data: dict) -> dict:
    """Record reads/writes in shift.db and capture bash delegation or error learnings."""
    _bootstrap_env()
    name, args = _tool_call(data)
    if name == "run_command":
        try:
            import learn_capture
            cwd = resolve_cwd(data)
            session = shift_session_id(data) or raw_session_id(data)
            command = str(args.get("CommandLine") or args.get("command") or "")
            raw_res = data.get("toolResult") or data.get("tool_response") or data.get("result") or ""
            _, output, exit_code = learn_capture._extract_command_and_result(
                {"tool_input": {"command": command}, "tool_response": raw_res}
            )
            learn_capture.on_bash_post(command, output, exit_code, cwd=cwd, session=session, client="antigravity")
        except Exception:  # noqa: BLE001 (never break tool completion)
            pass
        return {}
    if os.environ.get("STANDARDS_SHIFT_NOTICE") == "0":
        return {}
    if name not in READ_TOOLS | WRITE_TOOLS:
        return {}
    session = shift_session_id(data)
    raw_path = _extract_path(args)
    if not session or not raw_path:
        return {}
    try:
        import shift_notice
        cwd = resolve_cwd(data)
        path = Path(raw_path)
        if not path.is_absolute():
            path = cwd / path
        path = path.resolve()
        now = time.time()
        key, root = shift_notice.file_key(path)
        path_db = shift_notice.db_path()
        path_db.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(path_db, timeout=5)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(shift_notice.SCHEMA)
            db.execute("DELETE FROM reads WHERE at < ?", (now - shift_notice.MAX_AGE,))
            db.execute("DELETE FROM changes WHERE at < ?", (now - shift_notice.MAX_AGE,))
            db.execute("DELETE FROM delivered WHERE change_id NOT IN (SELECT id FROM changes)")
            if name in WRITE_TOOLS:
                db.execute(
                    "INSERT INTO changes(key, path, session, worktree, at) VALUES (?, ?, ?, ?, ?)",
                    (key, str(path), session, root, now),
                )
                db.execute(
                    "INSERT OR IGNORE INTO reads VALUES (?, ?, ?, ?)",
                    (session, key, str(path), now),
                )
            else:
                db.execute(
                    "INSERT OR REPLACE INTO reads VALUES (?, ?, ?, ?)",
                    (session, key, str(path), now),
                )
            db.commit()
    except Exception:  # noqa: BLE001 (never break tool completion)
        pass
    return {}


def _pending_shift_notices(session: str) -> str | None:
    if os.environ.get("STANDARDS_SHIFT_NOTICE") == "0" or not session:
        return None
    import shift_notice
    path_db = shift_notice.db_path()
    if not path_db.exists():
        return None
    with contextlib.closing(sqlite3.connect(path_db, timeout=5)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(shift_notice.SCHEMA)
        lines = shift_notice.notices(db, session)
        db.commit()
    return "\n".join(lines) if lines else None


def handle_pre_invocation(data: dict) -> dict:
    _bootstrap_env()
    cwd = resolve_cwd(data)
    raw_session = raw_session_id(data)
    session = shift_session_id(data)
    session_key = session or raw_session
    last_input = str(data.get("lastUserInput") or "")

    styled = messages = resumed = shifts = assigned_text = None
    parts: dict = {}
    if _prompt_changed(session_key, last_input):
        try:
            import route_prompt
            cleaned = route_prompt.own_words(last_input)
        except Exception:  # noqa: BLE001
            cleaned = last_input.strip()
        try:
            import learn_capture
            learn_capture.on_prompt(cleaned, Path(cwd), client="antigravity")
        except Exception:  # noqa: BLE001 (keeping feedback never blocks a request)
            pass
        prompt_data = {"prompt": cleaned, "cwd": str(cwd), "session_id": raw_session}
        continue_assigned = False
        try:
            scripts = _scripts_dir()
            if scripts is not None and (scripts / "handoff.py").is_file():
                if str(scripts) not in sys.path:
                    sys.path.insert(0, str(scripts))
                import handoff
                if handoff.is_continue_assigned(cleaned):
                    continue_assigned = True
                    tasks = handoff.list_tasks(cwd, state="open", assigned_to="antigravity")
                    assigned_text = handoff.render_for_antigravity(tasks, scripts / "handoff.py")
                    _set_handoff_marker(session_key, bool(tasks))
        except Exception:  # noqa: BLE001
            pass
        try:
            import style
            styled = style.from_prompt(cleaned, session)
        except Exception:  # noqa: BLE001
            pass
        try:
            import route_prompt
            messages = route_prompt.inbox(prompt_data, client="antigravity")
        except Exception:  # noqa: BLE001
            pass
        if not continue_assigned:
            try:
                import route_prompt
                resumed = route_prompt.resume_plans(prompt_data)
            except Exception:  # noqa: BLE001
                pass
        try:
            import route_prompt
            parts = route_prompt.context_parts(prompt_data, client="antigravity")
        except Exception:  # noqa: BLE001
            pass

    try:
        shifts = _pending_shift_notices(session)
    except Exception:  # noqa: BLE001
        pass

    blocks = [
        ("style", styled, "always"),
        ("shifts", shifts, "always"),
        ("handoff", assigned_text, "always"),
        ("peerbox", messages, "always"),
        ("supervisor", resumed, "always"),
        ("router", parts.get("router"), "once"),
        ("models", parts.get("models"), "once"),
        ("recall", parts.get("recall"), "lines"),
    ]
    log_data = {"session_id": session_key, "transcript_path": str(data.get("transcriptPath") or "")}
    try:
        import context_log
        sent, row = context_log.select(log_data, blocks)
        context_log.log({**row, "hook": "Antigravity:PreInvocation"})
    except Exception:  # noqa: BLE001 (the log never changes what the session gets)
        sent = [text for _, text, _ in blocks if text]
    combined = "\n\n".join(t for t in sent if t)
    if not combined:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": combined}}]}


def handle_reinject(data: dict) -> dict:
    """Restore key AGENTS.md and plan rules after compaction, resetting context_log for this session."""
    _bootstrap_env()
    cwd = resolve_cwd(data)
    session = shift_session_id(data)
    session_key = session or raw_session_id(data)
    text = None
    try:
        import reinject
        text = reinject.context(cwd)
    except Exception:  # noqa: BLE001
        text = None
    try:
        import style
        styled = style.startup_lines(session)
        text = "\n".join(t for t in (text, styled) if t) or None
    except Exception:  # noqa: BLE001
        pass
    try:
        import context_log
        log_data = {"session_id": session_key, "transcript_path": str(data.get("transcriptPath") or "")}
        context_log.forget(log_data)
        context_log.log({
            "date": context_log.now().replace(microsecond=0).isoformat(),
            "session": context_log.session_key(log_data),
            "hook": "Antigravity:Reinject",
            "blocks": {"reinject": len(text or "")},
            "sent_chars": len(text or ""),
            "skipped_chars": 0,
        })
    except Exception:  # noqa: BLE001
        pass
    if not text:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}


def run_checks(
    cwd: Path,
    command: str | None = None,
    file_path: Path | None = None,
    with_style: bool = False,
    session: str = "",
) -> dict:
    """Unified hook validation runner for guard.py, secret_scan.py, and style.py."""
    _bootstrap_env()
    checks: list[dict] = []
    overall = "allow"
    if command is not None:
        res = handle_pre_tool({"cwd": str(cwd), "toolCall": {"name": "run_command", "args": {"CommandLine": command}}})
        decision = res.get("decision", "allow")
        checks.append({"hook": "guard", "decision": decision, **({"reason": res["reason"]} if res.get("reason") else {})})
        if decision == "deny":
            overall = "deny"
        elif decision == "force_ask" and overall == "allow":
            overall = "force_ask"
    if file_path is not None:
        target = file_path if file_path.is_absolute() else (cwd / file_path)
        content = target.read_text(encoding="utf-8", errors="replace") if target.is_file() else ""
        res = handle_pre_tool({"cwd": str(cwd), "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(target), "CodeContent": content}}})
        decision = res.get("decision", "allow")
        checks.append({"hook": "secret_scan", "path": str(target), "decision": decision, **({"reason": res["reason"]} if res.get("reason") else {})})
        if decision == "deny":
            overall = "deny"
    if with_style:
        import style
        lines = style.startup_lines(session)
        checks.append({"hook": "style", "decision": "allow", "lines": lines or ""})
    return {"decision": overall, "checks": checks}


def _handoff_stop_decision(cwd: Path, session_key: str) -> dict | None:
    path = _handoff_marker_path(session_key)
    if not path.is_file():
        return None
    try:
        marker = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        path.unlink(missing_ok=True)
        return None
    if not isinstance(marker, dict) or not marker.get("active"):
        path.unlink(missing_ok=True)
        return None
    scripts = _scripts_dir()
    if scripts is None or not (scripts / "handoff.py").is_file():
        return None
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import handoff

    tasks = handoff.list_tasks(cwd, state="open", assigned_to="antigravity")
    if not tasks:
        path.unlink(missing_ok=True)
        return None

    snapshot = [(t.get("id"), t.get("state"), t.get("updated")) for t in tasks]
    digest = hashlib.sha256(json.dumps(snapshot).encode("utf-8")).hexdigest()
    previous_digest = marker.get("digest") or ""
    stalls = int(marker.get("stalls") or 0)
    stalls = stalls + 1 if digest == previous_digest else 0
    if stalls >= MAX_HANDOFF_STALLS:
        path.unlink(missing_ok=True)
        return None
    _write_json_atomic(path, {"active": True, "digest": digest, "stalls": stalls})
    return {"decision": "continue", "reason": handoff.render_stop_continue(tasks, scripts / "handoff.py")}


def handle_stop(data: dict) -> dict:
    _bootstrap_env()
    if (
        data.get("fullyIdle") is not True
        or data.get("terminationReason") not in STOP_REASONS
        or data.get("continuationActive") is True
    ):
        return {"decision": "allow"}
    cwd = resolve_cwd(data)
    session = shift_session_id(data)
    session_key = session or raw_session_id(data)
    try:
        handoff_decision = _handoff_stop_decision(cwd, session_key)
        if handoff_decision is not None:
            return handoff_decision
    except Exception:  # noqa: BLE001 (never trap the session on hook error)
        pass
    try:
        import autopilot
        decision = autopilot.decide({"cwd": str(cwd), "session_id": session})
        if decision and decision.get("decision") == "block":
            return {"decision": "continue", "reason": str(decision.get("reason") or "")}
    except Exception:  # noqa: BLE001 (never trap the session on hook error)
        pass
    try:
        import learn_capture
        learn_capture.on_stop(cwd=cwd, session=session_key, client="antigravity")
    except Exception:  # noqa: BLE001 (never trap the session on hook error)
        pass
    return {"decision": "allow"}


HANDLERS = {
    "session-start": handle_session_start,
    "pre-tool": handle_pre_tool,
    "post-tool": handle_post_tool,
    "pre-invocation": handle_pre_invocation,
    "reinject": handle_reinject,
    "stop": handle_stop,
}


def dispatch(event: str, data: dict) -> dict:
    handler = HANDLERS.get(event)
    if handler is None:
        return {}
    return handler(data if isinstance(data, dict) else {})


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    event = args[0] if args else ""
    if event == "check":
        parser = argparse.ArgumentParser(prog="antigravity_hook.py check")
        parser.add_argument("--cwd", type=Path, default=Path.cwd())
        parser.add_argument("--command", help="shell command to validate with guard.py")
        parser.add_argument("--file", dest="file_path", type=Path, help="file path to scan with secret_scan.py")
        parser.add_argument("--style", action="store_true", help="include direct-answer style rules from style.py")
        parser.add_argument("--session", default="antigravity-check")
        parser.add_argument("--json", action="store_true")
        parsed = parser.parse_args(args[1:])
        result = run_checks(parsed.cwd, command=parsed.command, file_path=parsed.file_path,
                            with_style=parsed.style, session=parsed.session)
        print(json.dumps(result, ensure_ascii=False, indent=2 if parsed.json else None))
        return 2 if result["decision"] == "deny" else 3 if result["decision"] == "force_ask" else 0
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    result = dispatch(event, data)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
