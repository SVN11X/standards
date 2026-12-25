#!/usr/bin/env python3
"""SessionStart hook after compaction: puts the repository's key rules and plan status back in context."""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import autopilot  # noqa: E402

SECTIONS = ("How to work", "Traffic light", "When sources disagree (highest first)")


def repository_root(start: Path) -> Path | None:
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def sections(text: str, wanted: tuple[str, ...]) -> list[str]:
    found, current = [], None
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            current = heading.group(1) if heading.group(1) in wanted else None
            if current:
                found.append(line)
            continue
        if current and line.strip():
            found.append(line)
    return found


def sdd_phase_line(root: Path) -> str | None:
    """One concise line describing active Spec Kit phase when .specify/ or docs/specs/* specs exist; 0 overhead otherwise."""
    candidates: list[Path] = []
    for base in (root / ".specify" / "specs", root / ".specify", root / "docs" / "specs"):
        if base.is_dir():
            candidates.extend(sorted(p for p in base.iterdir() if p.is_dir() and p.name != "memory"))
    active = next((d for d in reversed(candidates) if any((d / f).is_file() for f in ("tasks.md", "plan.md", "spec.md"))), None)
    if active is None:
        return None
    if (active / "tasks.md").is_file():
        t = (active / "tasks.md").read_text(encoding="utf-8", errors="ignore")
        phase = "implement" if re.search(r"^\s*[-*]\s+\[ \]\s+", t, re.MULTILINE) else "tasks"
    elif (active / "plan.md").is_file():
        phase = "plan"
    else:
        phase = "specify"
    rel = active.relative_to(root).as_posix()
    return f"SDD active spec ({rel}): phase {phase}. Keep spec, plan, tasks and code layers separated."


def context(cwd: Path) -> str | None:
    root = repository_root(cwd)
    if root is None or not (root / "AGENTS.md").exists():
        return None
    agents = (root / "AGENTS.md").read_text(encoding="utf-8", errors="ignore")
    lines = ["The conversation was compacted. These rules from AGENTS.md still apply. Read the whole file again before the next change."]
    lines += sections(agents, SECTIONS)
    lines.append(
        "Auto-orchestration stays active (no asking): run parallel agents (repo-scout, delegate-runner, item-worker, "
        f"up to {autopilot.parallel_limit()}) and local AI via orchestrate.py, execute.py and review.py from start to finish."
    )
    plan = root / "docs" / "improvement-plan.md"
    if plan.exists():
        text = plan.read_text(encoding="utf-8", errors="ignore")
        pending = re.findall(r"^\s*[-*]\s+\[ \]\s+(?!BLOCKED)(.+)$", text, re.MULTILINE)
        lines.append(f"Improvement plan: {len(pending)} pending items." + (f" Next: {pending[0][:200]}" if pending else ""))
    sdd = sdd_phase_line(root)
    if sdd:
        lines.append(sdd)
    marker = autopilot.marker_path(root)
    if marker is not None and marker.exists():
        lines.append("Autopilot is on. Keep working through the plan.")
    return "\n".join(lines)


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):  # UTF-8 from Claude Code. A Windows pipe reads cp1252 and PowerShell adds a BOM
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    text = context(Path(data.get("cwd") or os.getcwd()))
    try:
        import style
        text = "\n".join(t for t in (text, style.startup_lines(str(data.get("session_id") or ""))) if t) or None
    except Exception:  # noqa: BLE001 (the rules after compaction must still come back)
        pass
    try:
        import context_log
        # The compaction dropped what the hooks had added, so the next prompt gets all of it again.
        context_log.forget(data)
        context_log.log({"date": context_log.now().replace(microsecond=0).isoformat(), "session": context_log.session_key(data),
                         "hook": "SessionStart:compact", "blocks": {"reinject": len(text or "")},
                         "sent_chars": len(text or ""), "skipped_chars": 0})
    except Exception:  # noqa: BLE001
        pass
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
