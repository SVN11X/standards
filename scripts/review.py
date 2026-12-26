#!/usr/bin/env python3
"""Cross-model review: a different model than the author returns a JSON verdict on a diff.

Findings that cite files or lines outside the diff are dropped. One fix round runs
when a high finding survives validation. A diff longer than one part is reviewed one
part at a time, so the reviewer never gets a prompt cut at its context limit, and a
diff over the review limit is refused instead of judged in part.

Usage: python scripts/review.py DIFF_FILE --author MODEL --reviewer MODEL [--repo DIR]
       python scripts/review.py DIFF_FILE --check REPORT.json   (no model: coverage and cited lines of a finished review)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import orchestrate  # noqa: E402

SEVERITIES = ("high", "medium", "low")
DOC_SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
REQ_ID_RE = re.compile(r"\b(?:FR|NFR|REQ|US)-\d+\b")
DOC_CLARITY_RE = re.compile(r"\b(?:NEEDS CLARIFICATION|TODO|TBD|FIXME)\b", re.IGNORECASE)
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
HUNK_FULL = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)$")
# With num_ctx 4096 and a reply of 1500 tokens, 6000 characters of diff plus the instructions fit for code.
PART_CHARS = 6000
MAX_DIFF_CHARS = 100000


def diff_lines(diff: str) -> dict[str, set[int]]:
    """New-side line numbers that the diff shows, per file."""
    shown: dict[str, set[int]] = {}
    current, number = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line[4:].strip()
            current = None if name == "/dev/null" else (name[2:] if name.startswith("b/") else name)
            if current:
                shown.setdefault(current, set())
        elif line.startswith("--- ") or line.startswith("diff "):
            continue
        elif (match := HUNK.match(line)):
            number = int(match.group(1))
        elif current and line[:1] in ("+", " "):
            shown[current].add(number)
            number += 1
    return shown


def validate_findings(findings, shown: dict[str, set[int]]) -> tuple[list[dict], list[dict]]:
    """Split findings into kept and dropped. A finding must cite a file and lines the diff shows."""
    kept, dropped = [], []
    for item in findings if isinstance(findings, list) else []:
        if not isinstance(item, dict):
            dropped.append({"finding": item, "reason": "not an object"})
            continue
        start, end = item.get("line_start"), item.get("line_end", item.get("line_start"))
        reason = None
        if item.get("severity") not in SEVERITIES:
            reason = "unknown severity"
        elif not isinstance(item.get("message"), str) or not item["message"].strip():
            reason = "no message"
        elif item.get("file") not in shown:
            reason = "file not in diff"
        elif not all(isinstance(n, int) and not isinstance(n, bool) for n in (start, end)) or start > end:
            reason = "bad line range"
        elif not all(n in shown[item["file"]] for n in range(start, end + 1)):
            reason = "lines not in diff"
        if reason:
            dropped.append({"finding": item, "reason": reason})
        else:
            kept.append(item)
    return kept, dropped


def limits(conf: dict | None) -> dict:
    """The part size and the largest diff a review takes, from the review section of the policy."""
    spec = (conf or {}).get("review") or {}
    return {"part_chars": int(spec.get("part_chars", PART_CHARS)), "max_chars": int(spec.get("max_diff_chars", MAX_DIFF_CHARS))}


def file_blocks(diff: str) -> list[dict]:
    """Each file of a git diff: its name, its header lines and its hunks, each hunk with its @@ line first."""
    blocks: list[dict] = []
    for line in diff.splitlines():
        if line.startswith("diff --git ") or not blocks:
            blocks.append({"name": None, "header": [], "hunks": []})
        block = blocks[-1]
        if line.startswith("@@"):
            block["hunks"].append([line])
        elif block["hunks"]:
            block["hunks"][-1].append(line)
        else:
            block["header"].append(line)
            if line.startswith("+++ ") and line[4:].strip() != "/dev/null":
                block["name"] = line[4:].strip().removeprefix("b/")
            elif line.startswith("--- ") and block["name"] is None and line[4:].strip() != "/dev/null":
                block["name"] = line[4:].strip().removeprefix("a/")
    return [b for b in blocks if b["header"] or b["hunks"]]


def cut_hunk(hunk: list[str], limit: int) -> list[list[str]]:
    """A hunk longer than `limit` characters as several hunks with their own @@ lines, so each keeps the line
    numbers of the file and a finding on it is validated as before."""
    match = HUNK_FULL.match(hunk[0])
    if not match or len("\n".join(hunk)) <= limit:
        return [hunk]
    old, new, rest = int(match.group(1)), int(match.group(2)), match.group(3)
    pieces, body, size, counts = [], [], 0, [0, 0]

    def flush():
        pieces.append([f"@@ -{old},{counts[0]} +{new},{counts[1]} @@{rest}", *body])

    for line in hunk[1:]:
        if body and size + len(line) + 1 > limit:
            flush()
            old, new = old + counts[0], new + counts[1]
            body, size, counts = [], 0, [0, 0]
        body.append(line)
        size += len(line) + 1
        if line.startswith("-"):
            counts[0] += 1
        elif line.startswith("+"):
            counts[1] += 1
        elif not line.startswith("\\"):
            counts[0] += 1
            counts[1] += 1
    if body:
        flush()
    return pieces


def parts(diff: str, limit: int = PART_CHARS) -> list[str]:
    """The diff in parts of about `limit` characters. A part holds whole files when they fit, and a file is cut only
    between hunks, or inside a hunk longer than a part. Every part keeps the header of each file it shows."""
    if len(diff) <= limit:
        return [diff]
    chunks: list[str] = []
    for block in file_blocks(diff):
        head = "\n".join(block["header"])
        room = max(limit - len(head) - 1, 200)
        pieces = [piece for hunk in block["hunks"] for piece in cut_hunk(hunk, room)]
        group: list[str] = []
        for piece in ["\n".join(p) for p in pieces]:
            if group and len(head) + sum(len(g) + 1 for g in group) + len(piece) > limit:
                chunks.append("\n".join([head, *group]) + "\n")
                group = []
            group.append(piece)
        chunks.append("\n".join([head, *group]) + "\n")
    out, current = [], ""
    for chunk in chunks:
        if current and len(current) + len(chunk) > limit:
            out.append(current)
            current = ""
        current += chunk
    return [*out, current] if current else out


def change_map(diff: str) -> list[str]:
    return [b["name"] for b in file_blocks(diff) if b["name"]]


def changed_files(diff: str) -> list[str]:
    """Every file of the diff, also the ones without text lines: a binary, a pure rename or a mode change."""
    names = []
    for block in file_blocks(diff):
        header = re.match(r"diff --git .* b/(.+)$", block["header"][0]) if block["header"] else None
        name = block["name"] or (header.group(1) if header else None)
        if name and name not in names:
            names.append(name)
    return names


def new_side(diff: str) -> dict[tuple[str, int], str]:
    """The text of each line the diff shows, by file and new line number."""
    text: dict[tuple[str, int], str] = {}
    for block in file_blocks(diff):
        for hunk in block["hunks"]:
            match = HUNK.match(hunk[0])
            number = int(match.group(1)) if match else 0
            for line in hunk[1:]:
                if line[:1] in ("+", " "):
                    text[(block["name"], number)] = line[1:]
                    number += 1
    return text


def check_report(diff: str, report: dict) -> dict:
    """What a program can settle about a review: every file was read, and every finding points at the line it quotes."""
    report = report if isinstance(report, dict) else {}
    reviewed = report.get("reviewed") if isinstance(report.get("reviewed"), dict) else {}
    files, text = changed_files(diff), new_side(diff)
    missing = [name for name in files if not str(reviewed.get(name) or "").strip()]
    kept, dropped = validate_findings(report.get("findings"), diff_lines(diff))
    good = []
    for item in kept:
        quote = str(item.get("quote") or "").strip()
        lines = range(item["line_start"], item.get("line_end", item["line_start"]) + 1)
        if quote and any(quote in text.get((item["file"], n), "") for n in lines):
            good.append(item)
            continue
        places = [n for (name, n), line in text.items() if quote and name == item["file"] and quote in line]
        reason = "no quote" if not quote else f"the quote is on line {places[0]}" if len(places) == 1 else "the quote is not on the cited lines"
        dropped.append({"finding": item, "reason": reason})
    return {"files": len(files), "missing": missing, "findings": good, "dropped": dropped, "ok": not missing and not dropped}


def prompt_for(diff: str, scope: list[str] | None = None) -> str:
    whole = f" This diff is one part of a larger change to {', '.join(scope)}. Judge the lines shown here." if scope else ""
    return ("Review this diff. Reply with JSON only: {\"verdict\": \"pass\" or \"fail\", \"findings\": "
            "[{\"severity\": \"high|medium|low\", \"file\": str, \"line_start\": int, \"line_end\": int, "
            "\"message\": str}]}. Cite only lines the diff shows. Use high only for a defect that breaks "
            "behavior or security." + whole + "\n\n" + diff)


def ollama_reviewer(repo: Path, model: str):
    """A reviewer that goes through the same gate and Ollama call as every other model request. It gets the reply
    budget the review-diff bench class measured, so a real review is not cut where the bench was not."""
    def call(prompt: str) -> dict:
        data = orchestrate.delegate_ollama(prompt, model, want_json=True, repo=repo, task="review-diff")
        parsed = data.get("parsed")
        if not isinstance(parsed, dict):
            raise ValueError(f"reviewer gave no JSON ({data.get('state')})")
        return parsed
    return call


def one_pass(diff: str, reviewer, scope: list[str] | None = None) -> dict:
    try:
        raw = reviewer(prompt_for(diff, scope))
    except (OSError, ValueError) as error:
        return {"verdict": "error", "findings": [], "dropped": [], "error": str(error)[:300]}
    if not isinstance(raw, dict):
        return {"verdict": "error", "findings": [], "dropped": [], "error": "reply is not an object"}
    kept, dropped = validate_findings(raw.get("findings"), diff_lines(diff))
    if any(f["severity"] == "high" for f in kept):
        verdict = "fail"
    else:
        verdict = "warn" if kept else "pass"
    return {"verdict": verdict, "findings": kept, "dropped": dropped}


def review_parts(diff: str, reviewer, part_chars: int, seen: dict) -> dict:
    """One call per part. A part whose prompt was already judged in this review is not sent again: the reviewer
    runs at a fixed temperature and seed, so the same prompt gets the same answer. An error in any part ends
    the review, because a diff with an unjudged part cannot pass."""
    pieces = parts(diff, part_chars)
    scope = change_map(diff) if len(pieces) > 1 else None
    merged = {"verdict": "pass", "findings": [], "dropped": [], "parts": len(pieces), "calls": 0, "reused": 0}
    for piece in pieces:
        key = hashlib.sha256(prompt_for(piece, scope).encode("utf-8")).hexdigest()
        if key in seen:
            merged["reused"] += 1
            result = seen[key]
        else:
            merged["calls"] += 1
            result = one_pass(piece, reviewer, scope)
            if result["verdict"] != "error":
                seen[key] = result
        if result["verdict"] == "error":
            return {**merged, "verdict": "error", "error": result.get("error")}
        merged["findings"] += result["findings"]
        merged["dropped"] += result["dropped"]
    if any(f["severity"] == "high" for f in merged["findings"]):
        merged["verdict"] = "fail"
    elif merged["findings"]:
        merged["verdict"] = "warn"
    return merged


def review(diff: str, author: str, reviewer_model: str, reviewer, fixer=None, part_chars: int = PART_CHARS,
           max_chars: int = MAX_DIFF_CHARS) -> dict:
    """Review a diff. `reviewer(prompt) -> dict`. `fixer(findings) -> new diff` runs once on a high finding."""
    if not author or not reviewer_model or orchestrate.same_model(author, reviewer_model):
        return {"verdict": "blocked", "reason": "the reviewer must be a different model than the author",
                "findings": [], "dropped": [], "rounds": 0}
    if len(diff) > max_chars:
        return {"verdict": "blocked", "reason": f"the diff has {len(diff):,} characters, over the review limit of "
                f"{max_chars:,}. Split the work so a reviewer can judge all of it", "findings": [], "dropped": [], "rounds": 0}
    seen: dict = {}
    result = review_parts(diff, reviewer, part_chars, seen)
    result["rounds"] = 1
    if result["verdict"] == "fail" and fixer is not None:
        highs = [f for f in result["findings"] if f["severity"] == "high"]
        fixed = fixer(highs)
        if fixed and len(fixed) <= max_chars:
            second = review_parts(fixed, reviewer, part_chars, seen)
            second.update(rounds=2, first_findings=result["findings"], diff=fixed)
            return second
    return result


def analyze_docs(repo: Path, spec_dir: Path, plan_path: Path | None = None) -> dict:
    """Doc-vs-doc consistency audit across constitution.md, spec.md, plan.md and tasks.md."""
    base = spec_dir if spec_dir.is_absolute() else (Path(repo) / spec_dir)
    spec_file = base / "spec.md"
    plan_file = Path(plan_path) if plan_path else (base / "plan.md")
    tasks_file = base / "tasks.md"
    const_file = base / "constitution.md" if (base / "constitution.md").is_file() else (Path(repo) / ".specify" / "memory" / "constitution.md")
    findings: list[dict] = []

    def add(severity: str, file_label: str, message: str) -> None:
        findings.append({"severity": severity, "file": file_label, "message": message})

    if not spec_file.is_file():
        add("CRITICAL", "spec.md", "missing spec.md in spec directory")
        return {"verdict": "blocked", "blocked": True, "findings": findings,
                "counts": {s: sum(1 for f in findings if f["severity"] == s) for s in DOC_SEVERITIES}}

    spec_text = spec_file.read_text(encoding="utf-8", errors="ignore")
    plan_text = plan_file.read_text(encoding="utf-8", errors="ignore") if plan_file.is_file() else ""
    tasks_text = tasks_file.read_text(encoding="utf-8", errors="ignore") if tasks_file.is_file() else ""
    const_text = const_file.read_text(encoding="utf-8", errors="ignore") if const_file.is_file() else ""

    for name, body in (("spec.md", spec_text), ("plan.md", plan_text), ("tasks.md", tasks_text)):
        if not body:
            continue
        hit = DOC_CLARITY_RE.search(body)
        if hit:
            add("HIGH", name, f"contains unresolved clarification marker ({hit.group(0)})")

    if not re.search(r"^##\s+(?:Requirements|Acceptance|User Stories|Scope)\b", spec_text, re.IGNORECASE | re.MULTILINE) and not REQ_ID_RE.search(spec_text):
        add("HIGH", "spec.md", "missing requirements or acceptance section")

    spec_reqs = set(REQ_ID_RE.findall(spec_text))
    for name, body in (("plan.md", plan_text), ("tasks.md", tasks_text)):
        if not body:
            continue
        unknown = sorted(set(REQ_ID_RE.findall(body)) - spec_reqs)
        if spec_reqs and unknown:
            add("HIGH", name, f"references unknown requirement IDs not in spec.md: {', '.join(unknown)}")

    if spec_reqs and tasks_text:
        task_reqs = set(REQ_ID_RE.findall(tasks_text))
        uncovered = sorted(spec_reqs - task_reqs)
        if uncovered:
            add("HIGH", "tasks.md", f"spec requirements missing from tasks.md: {', '.join(uncovered)}")

    if const_text and plan_text:
        for m in re.finditer(r"^\s*[-*]?\s*(?:MUST NOT|NEVER|FORBIDDEN:)\s+([^\n.;]+)", const_text, re.IGNORECASE | re.MULTILINE):
            phrase = m.group(1).strip().lower()
            tokens = [t for t in re.findall(r"[a-z0-9_-]{3,}", phrase) if t not in {"use", "add", "run", "any"}]
            if tokens and all(tok in plan_text.lower() for tok in tokens[:3]):
                add("CRITICAL", "plan.md", f"contradicts constitution rule: {phrase[:80]}")

    for pair_neg, pair_pos in ((r"\boffline[- ]only\b|\bno external network\b", r"\bexternal api\b|\bremote webhook\b"),
                               (r"\bstatic[- ]only\b", r"\bpostgresql\b|\bserver database\b")):
        if re.search(pair_neg, spec_text, re.IGNORECASE) and re.search(pair_pos, plan_text, re.IGNORECASE):
            add("CRITICAL", "plan.md", "architecture in plan.md contradicts constraint in spec.md")

    import plan_contract
    for issue in plan_contract.constitution_check(None, Path(repo), spec_text=spec_text):
        if issue["field"] == "spec_separation":
            add("MEDIUM", "spec.md", issue["problem"])

    blocked = any(f["severity"] in ("CRITICAL", "HIGH") for f in findings)
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in DOC_SEVERITIES}
    verdict = "blocked" if blocked else ("warn" if findings else "pass")
    return {"verdict": verdict, "blocked": blocked, "findings": findings, "counts": counts}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("diff_file", nargs="?")
    parser.add_argument("--author")
    parser.add_argument("--reviewer")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--analyze-docs", dest="analyze_docs", help="path to SDD spec folder for doc-vs-doc analysis")
    parser.add_argument("--plan", help="optional path to plan.md when running --analyze-docs")
    parser.add_argument("--check", help="JSON report of a finished review: reviewed (file to what was checked) and findings")
    args = parser.parse_args(argv)
    if args.analyze_docs:
        result = analyze_docs(Path(args.repo), Path(args.analyze_docs), Path(args.plan) if args.plan else None)
        print(json.dumps(result, indent=2))
        return 1 if result["blocked"] else 0
    if args.check and args.diff_file:
        report = json.loads(Path(args.check).read_text(encoding="utf-8-sig"))
        result = check_report(Path(args.diff_file).read_text(encoding="utf-8", errors="replace"), report)
        print(json.dumps(result, indent=2))
        return 0 if result["ok"] else 1
    if not args.diff_file or not args.author or not args.reviewer:
        parser.error("diff_file, --author and --reviewer are required unless --analyze-docs or --check is set")
    diff = Path(args.diff_file).read_text(encoding="utf-8")
    result = review(diff, args.author, args.reviewer, ollama_reviewer(Path(args.repo), args.reviewer),
                    **limits(orchestrate.policy()))
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"] in ("pass", "warn") else 1


if __name__ == "__main__":
    import console
    console.safe_output()
    sys.exit(main())
