#!/usr/bin/env python3
"""Bring every repository of the owner to the released standard, one pull request each.

Each repository pins an exact version (`SVN11X/standards@v1.30.0`), in `.standard.yml` and in its workflows, so no
major tag has to be moved by force. For each repository whose default branch has a `.standard.yml` and an older pin or
an older AGENTS.md, this works in a fresh clone in a temporary folder: it writes the pin, regenerates the instruction
files, runs the check and opens a pull request. The folders of the owner are never touched. A repository that fails the
new check gets a draft with the errors. A second run does nothing where the pull request exists.

Usage: python scripts/sync_repos.py [plan|run] [--owner SVN11X] [--repo NAME ...] [--merge]
plan only reads. --merge hands each pull request that is not a draft to merge_when_green.py, which merges only when the
owner allowed it and every check passed.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import merge_when_green  # noqa: E402
import standard  # noqa: E402

BRANCH = "chore/standards-"
PIN = re.compile(r"^(standard:\s*)(\S+)@(v[\d.]+)", re.M)


def run(args: list[str], cwd: Path | None = None, check: bool = True) -> str:
    out = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if check and out.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:3])}: {(out.stderr or out.stdout).strip()[-300:]}")
    return out.stdout


def remote_file(repo: str, path: str) -> str | None:
    """A file of the default branch, or None when it is not there. Any other failure is an error, not an absence."""
    out = subprocess.run(["gh", "api", f"repos/{repo}/contents/{path}", "-q", ".content"], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        if "404" in out.stderr:
            return None
        raise RuntimeError(f"{repo}: {out.stderr.strip()[-200:]}")
    return base64.b64decode(out.stdout).decode("utf-8", errors="replace")


def number(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.lstrip("v").split("."))


def state(repo: str, target: str, source: str, read=remote_file) -> dict | None:
    """What one repository needs. None when it does not follow this standard."""
    pin = PIN.search(read(repo, ".standard.yml") or "")
    if not pin or pin[2] != source:
        return None
    found = standard.GENERATED_VERSION.search(read(repo, "AGENTS.md") or "")
    version = found["version"] if found else None
    current = pin[3] == target and version == target.lstrip("v")
    ahead = number(pin[3]) > number(target) or bool(version and number(version) > number(target))
    return {"repo": repo, "pin": pin[3], "agents": version, "needed": not current and not ahead}


def write_pin(folder: Path, source: str, target: str) -> list[str]:
    """Write the exact version in .standard.yml and in every place that names the pinned standard."""
    changed = []
    config = folder / ".standard.yml"
    # A README can be generated, so the template that holds the same clone line changes with it.
    paths = [config, folder / "README.md", folder / "README.en.md",
             *sorted((folder / ".github" / "workflows").glob("*.y*ml")),
             *sorted((folder / "templates").rglob("README*"))]
    for path in paths:
        if not path.is_file():
            continue
        raw = path.read_bytes().decode("utf-8")
        text = PIN.sub(lambda m: f"{m[1]}{source}@{target}", raw, count=1) if path == config else raw
        text = re.sub(rf"({re.escape(source)}/\.github/workflows/[\w.-]+)@v[\d.]+", rf"\g<1>@{target}", text)
        text = re.sub(rf"(--branch )v[\d.]+( https://github\.com/{re.escape(source)}\b)", rf"\g<1>{target}\g<2>", text)
        if text != raw:
            path.write_bytes(text.encode("utf-8"))
            changed.append(path.relative_to(folder).as_posix())
    return changed


def body(item: dict, target: str, errors: str) -> str:
    result = f"Fails, so this is a draft:\n\n```\n{errors[-2500:]}\n```" if errors else "`standard.py check .` passes with the new version."
    return f"""## Task

None. Opened by `scripts/sync_repos.py` of the standard after its release {target}.

## What I understood

This repository follows {item['pin']} and its AGENTS.md comes from {item['agents'] or 'an unknown version'}. Bring both to {target}.

## Assumptions

None.

## Decisions

- Pin the exact version. The next release opens its own pull request, so nothing changes here without one.

## Not done

- No code of this repository changed.

## How to verify

- {result}
"""


def remove(folder: Path) -> None:
    def writable(function, path, _):  # git marks its objects read-only on Windows
        os.chmod(path, stat.S_IWRITE)
        function(path)
    shutil.rmtree(folder, onerror=writable)


def open_requests(repo: str) -> list[dict]:
    found = json.loads(run(["gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "100", "--json", "number,headRefName,isDraft,url,isCrossRepository"]))
    return [p for p in found if p["headRefName"].startswith(BRANCH) and not p["isCrossRepository"]]


def sync(item: dict, source: str, target: str) -> dict:
    repo, branch = item["repo"], BRANCH + target
    try:
        before = open_requests(repo)
        same = next((p for p in before if p["headRefName"] == branch or p["headRefName"].startswith(branch + "-")), None)
        if same:
            return {**item, "result": "exists", "url": same["url"], "draft": same["isDraft"]}
        base = Path(tempfile.mkdtemp(prefix="standards-sync-"))
        try:
            folder = base / repo.split("/")[1]
            run(["gh", "repo", "clone", repo, str(folder), "--", "-q", "--depth", "1"])
            # A merged pull request can leave its branch behind, so the name also carries the commit it starts from.
            branch += "-" + run(["git", "rev-parse", "--short", "HEAD"], folder).strip()
            run(["git", "switch", "-q", "-c", branch], folder)
            write_pin(folder, source, target)
            tool = [sys.executable, str(ROOT / "scripts" / "standard.py")]
            run([*tool, "agents", str(folder)])
            checked = subprocess.run([*tool, "check", str(folder)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            errors = (checked.stdout + checked.stderr).strip() if checked.returncode else ""
            run(["git", "add", "-A"], folder)
            if not run(["git", "status", "--porcelain"], folder).strip():
                return {**item, "result": "nothing to change"}
            title = f"chore: follow standards {target}"
            run(["git", "commit", "-q", "-m", title], folder)
            run(["git", "push", "-q", "-u", "origin", branch], folder)
            text = base / "body.md"
            text.write_text(body(item, target, errors), encoding="utf-8")
            url = run(["gh", "pr", "create", "--repo", repo, "--head", branch, "--title", title, "--body-file", str(text),
                       *(["--draft"] if errors else [])], folder).strip().splitlines()[-1]
        finally:
            remove(base)
        for old in before:
            run(["gh", "pr", "close", str(old["number"]), "--repo", repo, "--comment", f"Replaced by {url}"])
        return {**item, "result": "draft, the check fails" if errors else "opened", "url": url, "draft": bool(errors)}
    except Exception as error:  # noqa: BLE001 (one repository that fails must not stop the others)
        return {**item, "result": f"failed: {error}"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", nargs="?", choices=("plan", "run"), default="plan")
    parser.add_argument("--owner", default="SVN11X")
    parser.add_argument("--repo", action="append", help="only this repository name, repeatable")
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--wait", type=int, default=900, help="seconds to wait for the checks of each pull request")
    args = parser.parse_args(argv)
    source, target = f"{args.owner}/standards", "v" + str(standard.base_config()["version"])
    if not run(["git", "ls-remote", "--tags", f"https://github.com/{source}", f"refs/tags/{target}"]).strip():
        print(f"{target} is not published. Release it first.", file=sys.stderr)
        return 1
    if args.repo:
        names = args.repo
    else:
        # Forks count too: one that has no .standard.yml of this standard is left out by state().
        listed = json.loads(run(["gh", "repo", "list", args.owner, "--no-archived", "--limit", "500", "--json", "name"]))
        names = [r["name"] for r in listed if r["name"] not in ("standards", "skills") and not r["name"].startswith("template-")]
    with ThreadPoolExecutor(6) as pool:
        states = [s for s in pool.map(lambda n: state(f"{args.owner}/{n}", target, source), names) if s]
    todo = [s for s in states if s["needed"]]
    print(f"{len(states)} repositories follow {source}, {len(todo)} are behind {target}.")
    if args.mode == "plan":
        for item in todo:
            print(f"  {item['repo']}: pin {item['pin']}, AGENTS.md {item['agents']}")
        return 0
    with ThreadPoolExecutor(3) as pool:
        done = list(pool.map(lambda item: sync(item, source, target), todo))
    if args.merge:
        def finish(item: dict) -> None:
            if item.get("url") and not item["draft"]:
                code = merge_when_green.main([item["url"].rsplit("/", 1)[1], "--repo", item["repo"], "--wait", str(args.wait)])
                item["result"] += ", merged" if code == 0 else ", left open"
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(finish, done))
    for item in done:
        print(f"  {item['repo']}: {item['result']} {item.get('url', '')}")
    return 1 if any(item["result"].startswith("failed") for item in done) else 0


if __name__ == "__main__":
    import console
    console.safe_output()
    sys.exit(main())
