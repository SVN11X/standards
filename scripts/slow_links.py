"""Check the links to a site that often does not answer. The other links are checked by lychee in selftest.yml.

A page that does not exist is an error. A site that does not answer is a warning, because nothing here can fix it.

Usage: python scripts/slow_links.py
"""
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# gameprogrammingpatterns.com timed out in the runs of 2026-12-27 and 2026-12-30 and worked minutes later.
# selftest.yml excludes it from lychee.
SITES = ("https://gameprogrammingpatterns.com",)
SKIP = {".git", ".claude", "node_modules"}
REACHABLE = {403, 429}


def links(root: Path, sites=SITES) -> dict[str, str]:
    """Each link to those sites and the first page that has it."""
    pattern = re.compile("(?:" + "|".join(map(re.escape, sites)) + r")(?![\w.-])[^\s)>\"'`\]]*")
    found: dict[str, str] = {}
    for page in sorted(root.rglob("*.md")):
        inside = page.relative_to(root)
        if not SKIP.intersection(inside.parts):
            for url in pattern.findall(page.read_text(encoding="utf-8")):
                found.setdefault(url.rstrip(".,;:"), inside.as_posix())
    return found


def state(url: str, tries: int = 2, timeout: float = 20) -> tuple[str, str]:
    reason = ""
    for _ in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout):
                return "ok", ""
        except urllib.error.HTTPError as error:
            if error.code in REACHABLE:
                return "ok", ""
            if error.code < 500:
                return "error", f"answers {error.code}"
            reason = f"answers {error.code}"
        except OSError as error:
            reason = f"does not answer ({error})"
    return "warning", reason


def main() -> int:
    found = links(ROOT)
    with ThreadPoolExecutor(4) as pool:
        states = dict(zip(found, pool.map(state, found)))
    for url, (kind, reason) in states.items():
        if kind != "ok":
            print(f"::{kind} file={found[url]}::{url} {reason}")
    kinds = [kind for kind, _ in states.values()]
    print(f"{len(found)} links: {kinds.count('error')} errors, {kinds.count('warning')} warnings")
    return 1 if "error" in kinds else 0


if __name__ == "__main__":
    sys.exit(main())
