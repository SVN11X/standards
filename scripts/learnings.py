#!/usr/bin/env python3
"""Cross-repo learning store for SVN11X/standards.

Captures recurring errors, model routing bypasses, missing MCP servers, repetitive
workflows, rule gaps, and library candidates from every repository worked on in
Claude Code or Antigravity, then feeds them back into standards automatically.

Database: ~/.standards/learnings.sqlite (or STANDARDS_HOME/learnings.sqlite).
Secrets are scanned with hooks/secret_scan.py and refused before storage.

Commands:
  record   store or increment one learning entry
  harvest  scan new failed delegation runs and high cache misses incrementally
  list     show recorded learnings filtered by status, category, or repository
  digest   rank open learnings by multi-repo spread and recurrence
  promote  append recurring open learnings to docs/improvement-plan.md
  close    close what a commit on main names or what nobody saw again in 30 days
  apply    mark a learning as resolved in standards
  dismiss  mark a learning as dismissed so it leaves the digest
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOKS_CANDIDATES = (
    HERE.parent / "hooks",
    *(Path(os.environ[k]) / "hooks" for k in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT") if os.environ.get(k)),
)
for _cand in HOOKS_CANDIDATES:
    if (_cand / "secret_scan.py").is_file() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))
        break

try:
    from secret_scan import scan as scan_secrets
except ImportError:  # pragma: no cover
    def scan_secrets(text: str) -> list[str]:
        return []

CATEGORIES = ("owner-feedback", "model-routing", "error-pattern", "mcp", "workflow", "library", "rule")
STATUSES = ("open", "applied", "dismissed")
EXPIRED = "not seen again in 30 days"
CLIENTS = ("claude", "antigravity", "opencode", "unknown")

SCHEMA = """
CREATE TABLE IF NOT EXISTS learnings (
  id INTEGER PRIMARY KEY,
  fingerprint TEXT NOT NULL UNIQUE,
  category TEXT NOT NULL,
  title TEXT NOT NULL,
  detail TEXT NOT NULL,
  evidence TEXT,
  repo TEXT NOT NULL,
  repos_json TEXT NOT NULL,
  client TEXT NOT NULL,
  target TEXT,
  occurrences INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'open',
  applied_in TEXT,
  created TEXT NOT NULL,
  updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_learnings_status ON learnings(status, occurrences DESC);
CREATE TABLE IF NOT EXISTS harvest_state (
  source TEXT PRIMARY KEY,
  cursor TEXT NOT NULL,
  updated TEXT NOT NULL
);
"""


def standards_home() -> Path:
    return Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards")


def db_path(override: Path | None = None) -> Path:
    if override is not None:
        override.parent.mkdir(parents=True, exist_ok=True)
        return override
    root = standards_home()
    root.mkdir(parents=True, exist_ok=True)
    return root / "learnings.sqlite"


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path(path), timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn


def normalize_signature(category: str, title: str) -> str:
    clean = re.sub(r"\b[0-9a-f]{7,40}\b", "<hex>", title.lower())
    clean = re.sub(r"\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}(?::\d{2})?\b", "<ts>", clean)
    clean = re.sub(r"\b\d+\b", "<n>", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return hashlib.sha256(f"{category}|{clean}".encode("utf-8")).hexdigest()[:24]


def _check_no_secrets(*texts: str | None) -> None:
    joined = "\n".join(t for t in texts if t)
    if not joined:
        return
    hits = scan_secrets(joined)
    if hits:
        raise ValueError(f"refused: learning text contains potential secret ({', '.join(hits)})")


def _row_to_dict(row: sqlite3.Row) -> dict:
    repos = []
    try:
        repos = json.loads(row["repos_json"])
    except (ValueError, TypeError):
        repos = [row["repo"]] if row["repo"] else []
    return {
        "id": row["id"],
        "fingerprint": row["fingerprint"],
        "category": row["category"],
        "title": row["title"],
        "detail": row["detail"],
        "evidence": row["evidence"],
        "repo": row["repo"],
        "repos": repos,
        "client": row["client"],
        "target": row["target"],
        "occurrences": row["occurrences"],
        "status": row["status"],
        "applied_in": row["applied_in"],
        "created": row["created"],
        "updated": row["updated"],
    }


def record(
    category: str,
    title: str,
    detail: str,
    repo: str,
    client: str = "unknown",
    target: str | None = None,
    evidence: str | None = None,
    fingerprint: str | None = None,
    db_file: Path | None = None,
) -> dict:
    """Insert a new learning or increment an existing one with the same fingerprint."""
    if category not in CATEGORIES:
        raise ValueError(f"category must be one of {CATEGORIES}")
    norm_client = client if client in CLIENTS else "unknown"
    clean_title = " ".join(str(title).split())[:220]
    clean_detail = " ".join(str(detail).split())[:800]
    clean_evidence = " ".join(str(evidence).split())[:400] if evidence else None
    clean_repo = str(repo or "unknown").strip()[:120] or "unknown"
    clean_target = str(target).strip()[:160] if target else None
    if not clean_title:
        raise ValueError("title must not be empty")
    _check_no_secrets(clean_title, clean_detail, clean_evidence)

    fp = fingerprint or normalize_signature(category, clean_title)
    ts = now_iso()
    with contextlib.closing(connect(db_file)) as db:
        existing = db.execute("SELECT * FROM learnings WHERE fingerprint = ?", (fp,)).fetchone()
        if existing is not None:
            repos = json.loads(existing["repos_json"])
            if clean_repo not in repos:
                repos.append(clean_repo)
            status = existing["status"]
            if status == "applied" or (status == "dismissed" and existing["applied_in"] == EXPIRED):
                status = "open"
            new_detail = clean_detail if len(clean_detail) > len(existing["detail"]) else existing["detail"]
            new_evidence = clean_evidence or existing["evidence"]
            new_target = existing["target"] or clean_target
            db.execute(
                "UPDATE learnings SET occurrences = occurrences + 1, repos_json = ?, repo = ?, "
                "client = ?, detail = ?, evidence = ?, target = ?, status = ?, updated = ? WHERE id = ?",
                (json.dumps(repos), clean_repo, norm_client, new_detail, new_evidence, new_target, status, ts, existing["id"]),
            )
            db.commit()
            row = db.execute("SELECT * FROM learnings WHERE id = ?", (existing["id"],)).fetchone()
            return _row_to_dict(row)
        cursor = db.execute(
            "INSERT INTO learnings(fingerprint, category, title, detail, evidence, repo, repos_json, "
            "client, target, occurrences, status, applied_in, created, updated) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'open', NULL, ?, ?)",
            (fp, category, clean_title, clean_detail, clean_evidence, clean_repo, json.dumps([clean_repo]),
             norm_client, clean_target, ts, ts),
        )
        db.commit()
        row = db.execute("SELECT * FROM learnings WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _row_to_dict(row)


def record_safe(**kwargs) -> dict | None:
    """Fail-open wrapper for hooks so learning capture never breaks a session."""
    try:
        return record(**kwargs)
    except (OSError, sqlite3.Error, ValueError):
        return None


def list_learnings(
    status: str = "open",
    category: str | None = None,
    repo: str | None = None,
    min_count: int = 1,
    limit: int = 20,
    db_file: Path | None = None,
) -> list[dict]:
    path = db_file or (standards_home() / "learnings.sqlite")
    if not path.is_file():
        return []
    clauses = ["occurrences >= ?"]
    params: list = [int(min_count)]
    if status and status != "all":
        clauses.append("status = ?")
        params.append(status)
    if category:
        clauses.append("category = ?")
        params.append(category)
    sql = "SELECT * FROM learnings WHERE " + " AND ".join(clauses) + " ORDER BY occurrences DESC, updated DESC"
    with contextlib.closing(connect(path)) as db:
        rows = [_row_to_dict(r) for r in db.execute(sql, params).fetchall()]
    if repo:
        rows = [r for r in rows if r["repo"] == repo or repo in r["repos"]]
    rows.sort(key=lambda r: (len(r["repos"]), r["occurrences"], r["updated"]), reverse=True)
    return rows[:limit]


def apply_learning(learning_id: int, commit: str | None = None, db_file: Path | None = None) -> bool:
    with contextlib.closing(connect(db_file)) as db:
        cur = db.execute(
            "UPDATE learnings SET status = 'applied', applied_in = ?, updated = ? WHERE id = ?",
            (commit or "applied", now_iso(), int(learning_id)),
        )
        db.commit()
        return cur.rowcount > 0


def dismiss_learning(learning_id: int, reason: str | None = None, db_file: Path | None = None) -> bool:
    with contextlib.closing(connect(db_file)) as db:
        cur = db.execute(
            "UPDATE learnings SET status = 'dismissed', applied_in = ?, updated = ? WHERE id = ?",
            (reason or "dismissed", now_iso(), int(learning_id)),
        )
        db.commit()
        return cur.rowcount > 0


CLOSES = re.compile(r"^Closes-learning:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
STALE_DAYS = 30


def close_resolved(standards_repo: Path | None = None, db_file: Path | None = None, now: dt.datetime | None = None) -> dict:
    """Close what is resolved. A commit on the main branch of standards with a line "Closes-learning: #12, #15"
    applies those. A captured error nobody saw again in 30 days is dismissed. What the owner said never expires.
    An item closed either way opens again when it comes back."""
    closed = {"applied": [], "expired": []}
    open_ids = {r["id"]: r for r in list_learnings(status="open", limit=10_000, db_file=db_file)}
    if standards_repo is not None:
        for ref in ("origin/main", "main"):
            ran = subprocess.run(["git", "-C", str(standards_repo), "log", ref, "--grep=^Closes-learning:", "-i", "-n", "200",
                                  "--format=%H%x1f%cI%x1f%B%x1e"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            if ran.returncode == 0:
                break
        for entry in (ran.stdout if ran.returncode == 0 else "").split("\x1e"):
            parts = entry.strip().split("\x1f")
            if len(parts) != 3:
                continue
            at = dt.datetime.fromisoformat(parts[1])
            for ids in CLOSES.findall(parts[2]):
                for number in map(int, re.findall(r"#(\d+)", ids)):
                    row = open_ids.get(number)
                    # Seen again after the commit means the fix did not hold, so it stays open.
                    if row and dt.datetime.fromisoformat(row["updated"]) <= at and apply_learning(number, parts[0][:12], db_file):
                        closed["applied"].append(number)
                        del open_ids[number]
    limit = (now or dt.datetime.now(dt.timezone.utc)) - dt.timedelta(days=STALE_DAYS)
    for number, row in open_ids.items():
        if row["category"] in ("error-pattern", "model-routing", "rule") and dt.datetime.fromisoformat(row["updated"]) < limit:
            if dismiss_learning(number, EXPIRED, db_file):
                closed["expired"].append(number)
    return closed


def _get_cursor(db: sqlite3.Connection, source: str) -> str:
    row = db.execute("SELECT cursor FROM harvest_state WHERE source = ?", (source,)).fetchone()
    return str(row["cursor"]) if row else ""


def _set_cursor(db: sqlite3.Connection, source: str, cursor: str) -> None:
    db.execute(
        "INSERT OR REPLACE INTO harvest_state(source, cursor, updated) VALUES (?, ?, ?)",
        (source, cursor, now_iso()),
    )
    db.commit()


def harvest(cwd: Path | None = None, client: str = "unknown", db_file: Path | None = None) -> dict:
    """Incrementally harvest signals from delegation runs and prompt cache misses."""
    captured = 0
    home = standards_home()
    try:
        with contextlib.closing(connect(db_file)) as db:
            run_cursor = _get_cursor(db, "runs")
            cache_cursor = _get_cursor(db, "cache_misses")
    except (OSError, sqlite3.Error):
        return {"captured": 0}

    runs_dir = home / "runs"
    newest_run = run_cursor
    if runs_dir.is_dir():
        for run_file in sorted(runs_dir.glob("*.json")):
            if run_file.name <= run_cursor:
                continue
            newest_run = max(newest_run, run_file.name)
            try:
                data = json.loads(run_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            state = str(data.get("state") or "")
            if state in ("passed", "verified", ""):
                continue
            executor = str(data.get("executor") or "unknown")
            model = str(data.get("model") or "unknown")
            reason = str(data.get("error") or data.get("reason") or state)[:200]
            repo_name = Path(str(data.get("repo") or (cwd or "unknown"))).name or "unknown"
            cat = "model-routing" if state in ("timeout", "no_change", "rate_limit", "unavailable", "auth") else "error-pattern"
            target = "settings/orchestration.yml" if cat == "model-routing" else "scripts/orchestrate.py"
            title = f"Delegated run failed ({executor}/{model}): {state}"
            detail = f"Executor {executor} with model {model} ended with state {state}: {reason}."
            if record_safe(
                category=cat,
                title=title,
                detail=detail,
                repo=repo_name,
                client=client,
                target=target,
                evidence=f"run:{run_file.stem}",
                db_file=db_file,
            ):
                captured += 1

    cache_file = home / "cache-misses.jsonl"
    newest_cache = cache_cursor
    if cache_file.is_file():
        try:
            lines = cache_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            lines = []
        for raw in lines[-100:]:
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            at = str(row.get("at") or "")
            if not at or at <= cache_cursor:
                continue
            newest_cache = max(newest_cache, at)
            missed = int(row.get("missed") or 0)
            reason = str(row.get("reason") or "")
            if missed >= 10000 or "unexplained" in reason:
                repo_name = cwd.name if cwd else "unknown"
                title = f"Large prompt cache miss ({reason[:80]})"
                detail = f"Prompt cache rewrote {missed:,} tokens on {row.get('model') or 'unknown'} because {reason}."
                if record_safe(
                    category="model-routing",
                    title=title,
                    detail=detail,
                    repo=repo_name,
                    client=client,
                    target="hooks/route_prompt.py",
                    evidence=f"cache-miss:{at}",
                    db_file=db_file,
                ):
                    captured += 1

    try:
        with contextlib.closing(connect(db_file)) as db:
            if newest_run != run_cursor:
                _set_cursor(db, "runs", newest_run)
            if newest_cache != cache_cursor:
                _set_cursor(db, "cache_misses", newest_cache)
    except (OSError, sqlite3.Error):
        pass
    return {"captured": captured}


def standards_startup_digest(limit: int = 5, script_path: Path | None = None, db_file: Path | None = None) -> str | None:
    """Concise summary injected at SessionStart when working inside SVN11X/standards."""
    try:
        rows = list_learnings(status="open", limit=limit, db_file=db_file)
    except (OSError, sqlite3.Error):
        return None
    if not rows:
        return None
    # One complaint from the owner matters more than a tool error seen many times.
    said = list_learnings(status="open", category="owner-feedback", limit=3, db_file=db_file)
    rows = (said + [r for r in rows if r["category"] != "owner-feedback"])[:limit]
    recurring = sum(1 for r in rows if r["occurrences"] >= 2 or len(r["repos"]) >= 2)
    cmd = f'python "{script_path}"' if script_path else "python scripts/learnings.py"
    lines = [f"Cross-repo learnings waiting for standards ({len(rows)} shown, {recurring} recurring):"]
    for row in rows:
        repos = ", ".join(row["repos"][:3])
        extra = f"+{len(row['repos']) - 3}" if len(row["repos"]) > 3 else ""
        target = f" -> {row['target']}" if row.get("target") else ""
        lines.append(f"- [#{row['id']} {row['category']}, {row['occurrences']}x in {repos}{extra}{target}] {row['title']}")
    lines.append(
        f"Inspect with `{cmd} digest`, promote recurring items with `{cmd} promote`, "
        "and close a fixed one with a line `Closes-learning: #<id>` in the commit. It closes when the commit reaches main."
    )
    return "\n".join(lines)


def repo_warnings(repo_name: str, limit: int = 3, db_file: Path | None = None) -> str | None:
    """Concise warnings for another repository from recurring open error/workflow learnings."""
    try:
        rows = list_learnings(status="open", min_count=2, limit=25, db_file=db_file)
    except (OSError, sqlite3.Error):
        return None
    said = [r for r in list_learnings(status="open", category="owner-feedback", limit=200, db_file=db_file) if repo_name in r["repos"]][:2]
    relevant = said + [
        r for r in rows
        if r["category"] in ("error-pattern", "workflow", "rule")
        and (repo_name in r["repos"] or len(r["repos"]) >= 2)
    ][:max(0, limit - len(said))]
    if not relevant:
        return None
    lines = ["Recurring cross-repo lessons to avoid repeating here:"]
    for row in relevant:
        lines.append(f"- [{row['category']}, {row['occurrences']}x] {row['title']}: {row['detail'][:160]}")
    return "\n".join(lines)


def promote(plan_path: Path, min_count: int = 2, db_file: Path | None = None) -> list[dict]:
    """Append recurring open learnings into docs/improvement-plan.md without duplicating existing items."""
    # The plan is a public file, and the owner's own words stay on this machine.
    rows = [r for r in list_learnings(status="open", min_count=min_count, limit=20, db_file=db_file) if r["category"] != "owner-feedback"]
    if not rows:
        return []
    existing = plan_path.read_text(encoding="utf-8", errors="ignore") if plan_path.is_file() else "# Improvement plan\n\n"
    added = []
    new_lines = []
    for row in rows:
        marker = f"[learning #{row['id']}]"
        if marker in existing:
            continue
        target = f" ({row['target']})" if row.get("target") else ""
        repos = ", ".join(row["repos"][:3])
        item = f"- [ ] {marker} [{row['category']}] {row['title']}{target} ({row['occurrences']}x in {repos})"
        new_lines.append(item[:235])
        added.append(row)
    if new_lines:
        section = "\n## Cross-repo learnings\n\n" if "## Cross-repo learnings" not in existing else "\n"
        updated = existing.rstrip() + "\n" + section + "\n".join(new_lines) + "\n"
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(updated, encoding="utf-8", newline="\n")
    return added


def format_rows(rows: list[dict]) -> str:
    if not rows:
        return "No learnings recorded."
    lines = []
    for r in rows:
        repos = ", ".join(r["repos"])
        target = f" -> {r['target']}" if r.get("target") else ""
        lines.append(
            f"#{r['id']} [{r['status']}] {r['category']} ({r['occurrences']}x, repos: {repos}{target}): "
            f"{r['title']} | {r['detail'][:180]}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    rec = sub.add_parser("record", help="record or increment one cross-repo learning")
    rec.add_argument("--category", choices=CATEGORIES, required=True)
    rec.add_argument("--title", required=True)
    rec.add_argument("--detail", required=True)
    rec.add_argument("--repo", default=Path.cwd().name)
    rec.add_argument("--client", choices=CLIENTS, default="unknown")
    rec.add_argument("--target", default=None)
    rec.add_argument("--evidence", default=None)

    close = sub.add_parser("close", help="close learnings a commit on main names, and errors not seen again in 30 days")
    close.add_argument("--repo", type=Path, default=HERE.parent, help="the standards repository")
    harv = sub.add_parser("harvest", help="harvest new failed runs and cache misses")
    harv.add_argument("--repo", type=Path, default=Path.cwd())
    harv.add_argument("--client", choices=CLIENTS, default="unknown")

    lst = sub.add_parser("list", help="list stored learnings")
    lst.add_argument("--status", choices=(*STATUSES, "all"), default="open")
    lst.add_argument("--category", choices=CATEGORIES, default=None)
    lst.add_argument("--repo", default=None)
    lst.add_argument("--limit", type=int, default=20)
    lst.add_argument("--json", action="store_true")

    dig = sub.add_parser("digest", help="rank open learnings for standards")
    dig.add_argument("--min-count", type=int, default=1)
    dig.add_argument("--limit", type=int, default=10)
    dig.add_argument("--json", action="store_true")

    prom = sub.add_parser("promote", help="append recurring open learnings to docs/improvement-plan.md")
    prom.add_argument("--min-count", type=int, default=2)
    prom.add_argument("--plan", type=Path, default=Path("docs/improvement-plan.md"))

    app = sub.add_parser("apply", help="mark a learning as applied in standards")
    app.add_argument("id", type=int)
    app.add_argument("--commit", default=None)

    dis = sub.add_parser("dismiss", help="dismiss a learning")
    dis.add_argument("id", type=int)
    dis.add_argument("--reason", default=None)

    args = parser.parse_args(argv)
    if args.command == "record":
        try:
            row = record(
                category=args.category,
                title=args.title,
                detail=args.detail,
                repo=args.repo,
                client=args.client,
                target=args.target,
                evidence=args.evidence,
            )
        except ValueError as err:
            print(err, file=sys.stderr)
            return 1
        print(f"recorded learning #{row['id']} ({row['occurrences']}x): {row['title']}")
        return 0
    if args.command == "close":
        res = close_resolved(args.repo.resolve())
        print(f"applied {res['applied'] or 'none'}, expired {res['expired'] or 'none'}")
        return 0
    if args.command == "harvest":
        res = harvest(args.repo.resolve(), client=args.client)
        print(f"harvested {res['captured']} learning(s)")
        return 0
    if args.command in ("list", "digest"):
        rows = list_learnings(
            status="open" if args.command == "digest" else args.status,
            category=getattr(args, "category", None),
            repo=getattr(args, "repo", None),
            min_count=getattr(args, "min_count", 1),
            limit=args.limit,
        )
        print(json.dumps(rows, indent=2, ensure_ascii=False) if args.json else format_rows(rows))
        return 0
    if args.command == "promote":
        added = promote(args.plan, min_count=args.min_count)
        print(f"promoted {len(added)} learning(s) to {args.plan}")
        return 0
    if args.command == "apply":
        ok = apply_learning(args.id, commit=args.commit)
        print(f"applied learning #{args.id}" if ok else f"no learning #{args.id}")
        return 0 if ok else 1
    if args.command == "dismiss":
        ok = dismiss_learning(args.id, reason=args.reason)
        print(f"dismissed learning #{args.id}" if ok else f"no learning #{args.id}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    try:
        import console
        console.safe_output()
    except ImportError:
        pass
    sys.exit(main())
