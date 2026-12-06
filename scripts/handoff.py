#!/usr/bin/env python3
"""Local task handoff queue from Claude Code (coordinator) to Antigravity (executor).

Claude Code owns planning and assignment, asks the owner before delegating to
Antigravity, and records approved tasks in $STANDARDS_HOME/handoff.sqlite.
Antigravity never starts queued tasks until the owner explicitly runs them
with "continuar con las tareas asignadas". Nothing invokes `agy` from outside.

Commands:
  add     queue a task assigned by Claude Code for Antigravity
  list    show assigned tasks for a repository
  start   mark a task as in_progress
  done    mark a task as done with its commit and verification summary
  block   mark a task as blocked with one question for Claude Code / the owner
  cancel  cancel a pending or active task
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

STATES = ("pending", "in_progress", "done", "blocked", "cancelled")
OPEN_STATES = ("pending", "in_progress")
POLITE_PREFIX = re.compile(
    r"^(?:por\s+favor,?|please,?|ahora,?|ok,?|dale,?|vale,?|bien,?|puedes|podr[ií]as|can\s+you|could\s+you)\s+"
)
CONTINUE_ES = re.compile(
    r"^(?:contin[uú](?:ar|a|á|e|é)|sigue|seguir|siga|retom(?:a|á|ar|e)|ejecut(?:a|á|ar|e)|haz|trabaj(?:a|á|ar|e)\s+en)"
    r"\s+(?:con\s+)?(?:las\s+|los\s+)?tareas?\s+asignadas?(?:\b|$)"
)
CONTINUE_EN = re.compile(
    r"^(?:continue(?:\s+with)?|run|work\s+on|resume)\s+(?:the\s+)?assigned\s+tasks?(?:\b|$)"
)
SLASH_CONTINUE = re.compile(r"^/(?:standards:)?assigned(?:-tasks)?(?=$|[\s:,])")
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  repo TEXT NOT NULL,
  assigned_by TEXT NOT NULL,
  assigned_to TEXT NOT NULL,
  title TEXT NOT NULL,
  instructions TEXT NOT NULL,
  allowed TEXT NOT NULL,
  verify TEXT NOT NULL,
  state TEXT NOT NULL,
  commit_sha TEXT,
  result TEXT,
  created TEXT NOT NULL,
  updated TEXT NOT NULL
);
"""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def db_path() -> Path:
    base = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards")
    return base / "handoff.sqlite"


def connect(path: Path | None = None) -> sqlite3.Connection:
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(target, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    return db


def _existing_dir(path: Path) -> Path:
    resolved = path.resolve()
    if resolved.is_dir():
        return resolved
    for parent in (resolved, *resolved.parents):
        if parent.is_dir():
            return parent
    return Path.cwd()


def repo_key(path: Path) -> str:
    """Normalized git top-level root or resolved path for matching across subfolders."""
    start = _existing_dir(Path(path))
    root: Path | None = None
    try:
        out = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            root = Path(out.stdout.strip()).resolve()
    except (OSError, subprocess.TimeoutExpired):
        root = None
    target = root or Path(path).resolve()
    normalized = os.path.normcase(str(target)).replace("\\", "/").rstrip("/")
    return normalized or "/"


def _row_to_dict(row: sqlite3.Row) -> dict:
    item = dict(row)
    try:
        parsed = json.loads(item.get("allowed") or "[]")
        item["allowed"] = [str(x) for x in parsed] if isinstance(parsed, list) else []
    except ValueError:
        item["allowed"] = []
    return item


def add_task(
    repo: Path,
    title: str,
    instructions: str,
    allowed: list[str] | None = None,
    verify: str = "",
    assigned_by: str = "claude",
    assigned_to: str = "antigravity",
) -> dict:
    task_id = uuid.uuid4().hex[:8]
    stamp = now()
    key = repo_key(repo)
    allowed_list = [str(item) for item in (allowed or []) if str(item).strip()]
    with contextlib.closing(connect()) as db:
        db.execute(
            "INSERT INTO tasks (id, repo, assigned_by, assigned_to, title, instructions, allowed, verify, state, "
            "commit_sha, result, created, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                task_id,
                key,
                assigned_by,
                assigned_to,
                title.strip(),
                instructions.strip(),
                json.dumps(allowed_list),
                verify.strip(),
                "pending",
                None,
                None,
                stamp,
                stamp,
            ),
        )
        db.commit()
        row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return _row_to_dict(row)


def list_tasks(
    repo: Path | None = None,
    state: str = "open",
    assigned_to: str | None = "antigravity",
) -> list[dict]:
    clauses: list[str] = []
    params: list[str] = []
    if repo is not None:
        clauses.append("repo = ?")
        params.append(repo_key(repo))
    if assigned_to is not None:
        clauses.append("assigned_to = ?")
        params.append(assigned_to)
    if state == "open":
        clauses.append("state IN ('pending', 'in_progress')")
    elif state != "all":
        if state not in STATES:
            raise ValueError(f"unknown state {state!r}")
        clauses.append("state = ?")
        params.append(state)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with contextlib.closing(connect()) as db:
        rows = db.execute(f"SELECT * FROM tasks{where} ORDER BY created ASC, rowid ASC", params).fetchall()
        return [_row_to_dict(row) for row in rows]


def update_task(
    task_id: str,
    state: str,
    commit_sha: str | None = None,
    result: str | None = None,
) -> dict:
    if state not in STATES:
        raise ValueError(f"unknown state {state!r}")
    stamp = now()
    with contextlib.closing(connect()) as db:
        existing = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if existing is None:
            raise KeyError(f"unknown handoff task: {task_id}")
        next_commit = commit_sha if commit_sha is not None else existing["commit_sha"]
        next_result = result if result is not None else existing["result"]
        db.execute(
            "UPDATE tasks SET state = ?, commit_sha = ?, result = ?, updated = ? WHERE id = ?",
            (state, next_commit, next_result, stamp, task_id),
        )
        db.commit()
        row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return _row_to_dict(row)


def is_continue_assigned(prompt: str) -> bool:
    """True when the owner explicitly asks to continue with tasks assigned by Claude Code."""
    raw = str(prompt or "").strip()
    if not raw or raw.startswith("¿") or raw.endswith("?"):
        return False
    text = re.sub(r"\s+", " ", raw).lower().rstrip(".! ")
    while True:
        matched = POLITE_PREFIX.match(text)
        if not matched:
            break
        text = text[matched.end():].lstrip()
    return bool(SLASH_CONTINUE.match(text) or CONTINUE_ES.match(text) or CONTINUE_EN.match(text))


def summary_line(repo: Path, assigned_to: str = "antigravity") -> str | None:
    tasks = list_tasks(repo, state="open", assigned_to=assigned_to)
    if not tasks:
        return None
    ids = ", ".join(task["id"] for task in tasks)
    return (
        f"Claude Code assigned {len(tasks)} task(s) for this repository ({ids}). "
        'Do not start them until the owner says "continuar con las tareas asignadas".'
    )


def claude_status_line(repo: Path) -> str | None:
    tasks = list_tasks(repo, state="all", assigned_to="antigravity")
    counts = {state: 0 for state in ("pending", "in_progress", "done", "blocked")}
    for task in tasks:
        if task["state"] in counts:
            counts[task["state"]] += 1
    parts = [f"{counts[state]} {state}" for state in ("pending", "in_progress", "done", "blocked") if counts[state]]
    if not parts:
        return None
    return (
        f"Antigravity handoff queue for this repository: {', '.join(parts)} "
        "(inspect with `handoff.py list --repo . --state all`)."
    )


def render_for_antigravity(tasks: list[dict], script_path: Path) -> str:
    if not tasks:
        return (
            "Owner activated the Claude Code handoff queue, and there are no open assigned tasks for this "
            f'repository in handoff.sqlite. Run `python "{script_path}" list --repo . --state all` to inspect '
            "previous tasks and tell the owner."
        )
    lines = [
        "Claude Code handoff active (the owner asked to continue with the assigned tasks). "
        "Claude Code leads and Antigravity must obey and execute these tasks in order, while keeping safety "
        "guardrails (guard, secret_scan, and AGENTS.md traffic light for destructive or red actions):"
    ]
    for task in tasks:
        detail = f"- [{task['id']}] ({task['state']}) {task['title']}: {task['instructions']}"
        if task["allowed"]:
            detail += f" Allowed: {', '.join(task['allowed'])}."
        if task["verify"]:
            detail += f" Verify: `{task['verify']}`."
        lines.append(detail)
    lines.append(
        f'For each task: run `python "{script_path}" start <id>`, implement and run its verification, '
        f'then run `python "{script_path}" done <id> --commit <sha> --summary "<result>"` '
        f'(or `python "{script_path}" block <id> --reason "<question>"` if blocked).'
    )
    return "\n".join(lines)


def render_stop_continue(tasks: list[dict], script_path: Path) -> str:
    """Build a concise continuation instruction for the Stop hook while assigned tasks remain open."""
    nxt = tasks[0]
    remaining = len(tasks)
    noun = "task remains" if remaining == 1 else "tasks remain"
    return (
        f"Claude Code handoff still active: {remaining} open assigned {noun}. "
        f"Next is [{nxt['id']}] ({nxt['state']}) {nxt['title']}. "
        f'Continue executing assigned tasks in order, run `python "{script_path}" done <id> --commit <sha> '
        f'--summary "<result>"` after verifying each one, or run `python "{script_path}" block <id> '
        '--reason "<question>"` if blocked.'
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    add_p = sub.add_parser("add", help="queue a task assigned to Antigravity")
    add_p.add_argument("--repo", default=".")
    add_p.add_argument("--title", required=True)
    add_p.add_argument("--task", required=True)
    add_p.add_argument("--allow", action="append", default=[])
    add_p.add_argument("--verify", default="")
    add_p.add_argument("--by", default="claude")
    add_p.add_argument("--to", default="antigravity")
    add_p.add_argument("--json", action="store_true")

    list_p = sub.add_parser("list", help="list assigned tasks")
    list_p.add_argument("--repo", default=".")
    list_p.add_argument("--state", choices=("open", "all", *STATES), default="open")
    list_p.add_argument("--to", default="antigravity")
    list_p.add_argument("--all-repos", action="store_true")
    list_p.add_argument("--json", action="store_true")

    start_p = sub.add_parser("start", help="mark a task in_progress")
    start_p.add_argument("id")
    start_p.add_argument("--json", action="store_true")

    done_p = sub.add_parser("done", help="mark a task done")
    done_p.add_argument("id")
    done_p.add_argument("--commit", default="")
    done_p.add_argument("--summary", default="")
    done_p.add_argument("--json", action="store_true")

    block_p = sub.add_parser("block", help="mark a task blocked")
    block_p.add_argument("id")
    block_p.add_argument("--reason", required=True)
    block_p.add_argument("--json", action="store_true")

    cancel_p = sub.add_parser("cancel", help="cancel a task")
    cancel_p.add_argument("id")
    cancel_p.add_argument("--reason", default="")
    cancel_p.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "add":
            item = add_task(
                Path(args.repo),
                args.title,
                args.task,
                allowed=args.allow,
                verify=args.verify,
                assigned_by=args.by,
                assigned_to=args.to,
            )
            print(json.dumps(item, ensure_ascii=False, indent=2) if args.json else f"queued {item['id']}: {item['title']}")
            return 0
        if args.command == "list":
            rows = list_tasks(None if args.all_repos else Path(args.repo), state=args.state, assigned_to=args.to)
            if args.json:
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            elif not rows:
                print("No handoff tasks found.")
            else:
                for row in rows:
                    print(f"{row['id']} [{row['state']}] {row['title']}")
            return 0
        if args.command == "start":
            item = update_task(args.id, "in_progress")
        elif args.command == "done":
            item = update_task(args.id, "done", commit_sha=args.commit or None, result=args.summary or None)
        elif args.command == "block":
            item = update_task(args.id, "blocked", result=args.reason)
        else:
            item = update_task(args.id, "cancelled", result=args.reason or None)
        print(json.dumps(item, ensure_ascii=False, indent=2) if args.json else f"{item['id']} -> {item['state']}")
        return 0
    except (KeyError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import console
    console.safe_output()
    sys.exit(main())
