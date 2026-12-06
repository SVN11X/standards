#!/usr/bin/env python3
"""Local bidirectional task handoff queue between Claude Code and Antigravity.

Tasks and session handovers live in $STANDARDS_HOME/handoff.sqlite. Neither client
ever invokes the other's CLI over personal OAuth; instead, a session records a
structured handover (git branch, HEAD, changed files, active plan, next step) and
the target client resumes directly with `handoff.py resume` or `/assigned-tasks`.

Commands:
  add       queue an assigned task
  handover  capture repo state and hand work off to the other client
  resume    show the compact handover context and open tasks for the active client
  list      show assigned tasks for a repository
  start     mark a task as in_progress
  done      mark a task as done with its commit and verification summary
  block     mark a task as blocked with one question for the owner
  cancel    cancel a pending or active task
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
  context TEXT,
  created TEXT NOT NULL,
  updated TEXT NOT NULL
);
"""
CLIENT_ALIASES = {
    "claude": ("claude", "claude-code"),
    "claude-code": ("claude-code", "claude"),
    "antigravity": ("antigravity",),
}


def normalize_client(name: str | None) -> str:
    raw = str(name or "").strip().lower()
    if raw in ("claude", "claude-code"):
        return "claude-code"
    if raw == "antigravity":
        return "antigravity"
    return raw or "antigravity"


def client_aliases(name: str | None) -> tuple[str, ...]:
    raw = str(name or "").strip().lower()
    return CLIENT_ALIASES.get(raw, (raw,)) if raw else ()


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
    cols = {row["name"] for row in db.execute("PRAGMA table_info(tasks)").fetchall()}
    if "context" not in cols:
        db.execute("ALTER TABLE tasks ADD COLUMN context TEXT")
        db.commit()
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
    try:
        ctx = json.loads(item.get("context") or "{}")
        item["context"] = ctx if isinstance(ctx, dict) else {}
    except ValueError:
        item["context"] = {}
    return item


def _git_out(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=5, check=False)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _active_plan_info(root: Path, plan_ref: str = "") -> dict:
    plans_dir = root / ".git" / "standards" / "plans"
    candidate: Path | None = None
    if plan_ref:
        direct = Path(plan_ref)
        if not direct.is_absolute():
            direct = root / plan_ref
        if direct.is_file():
            candidate = direct
        elif (plans_dir / f"{plan_ref}.json").is_file():
            candidate = plans_dir / f"{plan_ref}.json"
    elif plans_dir.is_dir():
        found = sorted(plans_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if found:
            candidate = found[0]
    if candidate is None:
        return {"plan_id": plan_ref or None, "plan_path": None}
    try:
        data = json.loads(candidate.read_text(encoding="utf-8"))
        plan_id = str(data.get("plan_id") or candidate.stem)
        return {"plan_id": plan_id, "plan_path": str(candidate), "goal": str(data.get("goal") or "")[:180]}
    except (OSError, ValueError):
        return {"plan_id": plan_ref or candidate.stem, "plan_path": str(candidate)}


def capture_repo_state(repo: Path, plan_ref: str = "") -> dict:
    """Capture a lightweight git and plan snapshot on disk for cross-provider resumption."""
    start = _existing_dir(Path(repo))
    top = _git_out(start, "rev-parse", "--show-toplevel")
    root = Path(top).resolve() if top else start
    branch = _git_out(root, "rev-parse", "--abbrev-ref", "HEAD") or None
    head = _git_out(root, "rev-parse", "--short", "HEAD") or None
    raw_status = _git_out(root, "status", "--short")
    status_lines = [line for line in raw_status.splitlines()[:20] if line.strip()]
    plan_info = _active_plan_info(root, plan_ref)
    return {
        "repo_root": str(root),
        "branch": branch,
        "head": head,
        "status_lines": status_lines,
        **plan_info,
    }


def add_task(
    repo: Path,
    title: str,
    instructions: str,
    allowed: list[str] | None = None,
    verify: str = "",
    assigned_by: str = "claude",
    assigned_to: str = "antigravity",
    context: dict | None = None,
) -> dict:
    task_id = uuid.uuid4().hex[:8]
    stamp = now()
    key = repo_key(repo)
    allowed_list = [str(item) for item in (allowed or []) if str(item).strip()]
    context_json = json.dumps(context, ensure_ascii=False) if context else None
    with contextlib.closing(connect()) as db:
        db.execute(
            "INSERT INTO tasks (id, repo, assigned_by, assigned_to, title, instructions, allowed, verify, state, "
            "commit_sha, result, context, created, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
                context_json,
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
        aliases = client_aliases(assigned_to)
        if len(aliases) == 1:
            clauses.append("assigned_to = ?")
            params.append(aliases[0])
        else:
            marks = ", ".join("?" for _ in aliases)
            clauses.append(f"assigned_to IN ({marks})")
            params.extend(aliases)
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


def handover(
    repo: Path,
    from_client: str,
    to_client: str,
    title: str,
    summary: str,
    next_step: str,
    allowed: list[str] | None = None,
    verify: str = "",
    plan_ref: str = "",
    record_memory: bool = True,
) -> dict:
    """Record a session handover in handoff.sqlite (and memory.db) so another provider mode can resume in one step."""
    src = normalize_client(from_client)
    dst = normalize_client(to_client)
    snapshot = capture_repo_state(repo, plan_ref=plan_ref)
    ctx = {
        **snapshot,
        "from_client": src,
        "to_client": dst,
        "summary": summary.strip(),
        "next_step": next_step.strip(),
    }
    instructions = f"Summary: {summary.strip()}\nNext step: {next_step.strip()}"
    item = add_task(
        repo,
        title=title,
        instructions=instructions,
        allowed=allowed,
        verify=verify,
        assigned_by=src,
        assigned_to=dst,
        context=ctx,
    )
    if record_memory:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import memory
            repo_name = Path(snapshot["repo_root"]).name
            note = (
                f"Handover {src}->{dst} ({title.strip()}): {summary.strip()[:160]}. "
                f"Next: {next_step.strip()[:140]} (branch={snapshot.get('branch')}, head={snapshot.get('head')})."
            )
            with contextlib.closing(memory.connect()) as mdb:
                mem_id = memory.add(mdb, "summary", note, repo=repo_name, ref=f"handoff {item['id']}", source="tool")
            ctx["memory_id"] = mem_id
            with contextlib.closing(connect()) as db:
                db.execute("UPDATE tasks SET context = ? WHERE id = ?", (json.dumps(ctx, ensure_ascii=False), item["id"]))
                db.commit()
            item["context"] = ctx
        except Exception:  # noqa: BLE001 (memory note is supplemental; handover in sqlite always succeeds)
            pass
    item["resume_command"] = f'python "{Path(__file__).resolve()}" resume --repo . --for {dst}'
    return item


def resume_bundle(repo: Path, for_client: str | None = None, start_next: bool = False) -> dict:
    """Load open handover tasks and current git/recall state for one client without re-reading the repository."""
    if for_client:
        target = normalize_client(for_client)
    else:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import orchestrate
            target = normalize_client(orchestrate.active_provider_mode()[0])
        except Exception:  # noqa: BLE001
            target = "antigravity"
    tasks = list_tasks(repo, state="open", assigned_to=target)
    if start_next and tasks and tasks[0]["state"] == "pending":
        updated = update_task(tasks[0]["id"], "in_progress")
        tasks[0] = updated
    live = capture_repo_state(repo)
    latest_ctx = next((t.get("context") or {} for t in tasks if t.get("context")), {})
    drifted = bool(latest_ctx.get("head") and live.get("head") and latest_ctx["head"] != live["head"])
    recall_hints: list[str] = []
    if tasks:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import recall
            query = f"{tasks[0]['title']} {tasks[0]['instructions']}"
            recall_hints = recall.lines(Path(live["repo_root"]), query, budget_chars=500)
        except Exception:  # noqa: BLE001
            recall_hints = []
    return {
        "client": target,
        "repo": live["repo_root"],
        "live": live,
        "handover": latest_ctx,
        "head_drifted": drifted,
        "tasks": tasks,
        "recall": recall_hints,
    }


def render_resume(bundle: dict, script_path: Path | None = None) -> str:
    script = script_path or Path(__file__).resolve()
    client = bundle["client"]
    tasks = bundle.get("tasks") or []
    if not tasks:
        return (
            f"No open handover tasks for {client} in this repository. "
            f'Run `python "{script}" list --repo . --state all --to {client}` to inspect history.'
        )
    live = bundle.get("live") or {}
    ctx = bundle.get("handover") or {}
    lines = [
        f"Provider handover active for {client} ({len(tasks)} open task(s)). "
        f"Git now: branch={live.get('branch') or '?'} head={live.get('head') or '?'}"
        + (f" (handed over at {ctx.get('branch') or '?'}@{ctx.get('head')})" if ctx.get("head") else "")
        + (" [HEAD changed since handover]" if bundle.get("head_drifted") else "")
        + "."
    ]
    if ctx.get("plan_id") or ctx.get("plan_path"):
        lines.append(f"Active plan: {ctx.get('plan_id') or '-'} ({ctx.get('plan_path') or 'no file'}).")
    if ctx.get("status_lines"):
        lines.append("Handover dirty files: " + "; ".join(ctx["status_lines"][:6]) + ".")
    for task in tasks:
        detail = f"- [{task['id']}] ({task['state']}) {task['title']}: {task['instructions']}"
        if task["allowed"]:
            detail += f" Allowed: {', '.join(task['allowed'])}."
        if task["verify"]:
            detail += f" Verify: `{task['verify']}`."
        lines.append(detail)
    if bundle.get("recall"):
        lines.append("Recalled context: " + " | ".join(bundle["recall"][:2]))
    lines.append(
        f'Commands: `python "{script}" start <id>`, `python "{script}" done <id> --commit <sha> --summary "<result>"`, '
        f'or `python "{script}" block <id> --reason "<question>"`.'
    )
    return "\n".join(lines)


def summary_line(repo: Path, assigned_to: str = "antigravity") -> str | None:
    tasks = list_tasks(repo, state="open", assigned_to=assigned_to)
    if not tasks:
        return None
    ids = ", ".join(task["id"] for task in tasks)
    if normalize_client(assigned_to) == "claude-code":
        return (
            f"Antigravity handed over {len(tasks)} task(s) for this repository ({ids}). "
            'Say "continuar con las tareas asignadas" or run `handoff.py resume --repo . --for claude-code` to resume.'
        )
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

    add_p = sub.add_parser("add", help="queue a task assigned to Antigravity or Claude Code")
    add_p.add_argument("--repo", default=".")
    add_p.add_argument("--title", required=True)
    add_p.add_argument("--task", required=True)
    add_p.add_argument("--allow", action="append", default=[])
    add_p.add_argument("--verify", default="")
    add_p.add_argument("--by", default="claude")
    add_p.add_argument("--to", default="antigravity")
    add_p.add_argument("--json", action="store_true")

    ho_p = sub.add_parser("handover", help="capture repo/plan state and hand work off to the other provider mode")
    ho_p.add_argument("--repo", default=".")
    ho_p.add_argument("--from", dest="from_client", required=True, choices=["claude", "claude-code", "antigravity"])
    ho_p.add_argument("--to", dest="to_client", required=True, choices=["claude", "claude-code", "antigravity"])
    ho_p.add_argument("--title", required=True)
    ho_p.add_argument("--summary", required=True)
    ho_p.add_argument("--next", dest="next_step", required=True)
    ho_p.add_argument("--allow", action="append", default=[])
    ho_p.add_argument("--verify", default="")
    ho_p.add_argument("--plan", dest="plan_ref", default="")
    ho_p.add_argument("--no-memory", action="store_true")
    ho_p.add_argument("--json", action="store_true")

    res_p = sub.add_parser("resume", help="show compact handover state and open tasks to resume in one step")
    res_p.add_argument("--repo", default=".")
    res_p.add_argument("--for", dest="for_client", choices=["claude", "claude-code", "antigravity"])
    res_p.add_argument("--start", action="store_true", help="mark the first pending task as in_progress")
    res_p.add_argument("--json", action="store_true")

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
        if args.command == "handover":
            item = handover(
                Path(args.repo),
                from_client=args.from_client,
                to_client=args.to_client,
                title=args.title,
                summary=args.summary,
                next_step=args.next_step,
                allowed=args.allow,
                verify=args.verify,
                plan_ref=args.plan_ref,
                record_memory=not args.no_memory,
            )
            print(json.dumps(item, ensure_ascii=False, indent=2) if args.json
                  else f"handed over {item['id']} ({item['assigned_by']} -> {item['assigned_to']}): {item['resume_command']}")
            return 0
        if args.command == "resume":
            bundle = resume_bundle(Path(args.repo), for_client=args.for_client, start_next=args.start)
            print(json.dumps(bundle, ensure_ascii=False, indent=2) if args.json else render_resume(bundle))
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
