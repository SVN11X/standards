#!/usr/bin/env python3
"""Renew the free check of the OpenCode models already in local.yml, from the official models page.

It fails closed. An entry is renewed only when the page lists its exact id, shows its prices as Free, does not
deprecate it and states for that model zero retention and no training. It never adds a model and never touches
another key. The page is untrusted data: it is only compared with fixed text, never followed.
"""
import argparse
import datetime as dt
import os
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import console  # noqa: E402
import orchestrate  # noqa: E402

URL = "https://opencode.ai/docs/console/models/"
HOST = "opencode.ai"
PREFIX = "opencode/"
AGENT = "standards-free-models/1"
TIMEOUT_S = 10
MAX_BYTES = 2_000_000
DUE_DAYS = 5
RETRY_HOURS = 24
LOG_LINES = 200

ENDPOINT_HEAD = ("Model", "Model ID", "Endpoint", "AI SDK Package")
PRICE_HEAD = ("Model", "Input", "Output", "Cached Read", "Cached Write")
DEPRECATED_HEAD = ("Model", "Deprecation date")
# The whole bullet must match, so an added condition or exception stops the renewal.
STATEMENT = (r"{name} is (?:free|available) on OpenCode for a limited time\. Its provider follows a "
             r"zero-retention policy and does not use your data for model training\.")
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
STRUCK = {"del", "s", "strike"}


class Page(HTMLParser):
    """Table rows and list items, each with the id of the heading above it and whether it has struck text."""

    def __init__(self):
        super().__init__()
        self.section = ""
        self.tables: list[dict] = []
        self.items: list[tuple[str, str, bool]] = []
        self.row = self.cell = self.item = None
        self.struck = False

    def handle_starttag(self, tag, attrs):
        if tag in HEADINGS:
            self.section = dict(attrs).get("id") or ""
        elif tag == "table":
            self.tables.append({"head": (), "rows": []})
        elif tag == "tr":
            self.row, self.struck = [], False
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag == "li":
            self.item, self.struck = [], False
        elif tag in STRUCK or "line-through" in (dict(attrs).get("style") or ""):
            self.struck = True

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append((tag, " ".join("".join(self.cell).split())))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.tables and self.row:
                values = tuple(text for _, text in self.row)
                if all(kind == "th" for kind, _ in self.row):
                    self.tables[-1]["head"] = values
                else:
                    self.tables[-1]["rows"].append((values, self.struck))
            self.row = None
        elif tag == "li" and self.item is not None:
            self.items.append((self.section, " ".join("".join(self.item).split()), self.struck))
            self.item = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
        elif self.item is not None:
            self.item.append(data)

    def rows(self, head: tuple) -> list[tuple[tuple, bool]]:
        return [row for table in self.tables if table["head"] == head for row in table["rows"] if len(row[0]) == len(head)]


def judge(page: Page, model: str) -> tuple[bool, str]:
    """Whether the page supports renewing this model, and why."""
    if not model.startswith(PREFIX):
        return False, "not an OpenCode model, this page says nothing about it"
    ident = model[len(PREFIX):]
    endpoints, prices, deprecated = (page.rows(head) for head in (ENDPOINT_HEAD, PRICE_HEAD, DEPRECATED_HEAD))
    privacy = [text for section, text, _ in page.items if section == "privacy"]
    if not (endpoints and prices and deprecated and privacy):
        return False, "the page could not be read: an expected table or the privacy list is missing"
    found = [row for row in endpoints if row[0][1] == ident]
    if len(found) != 1:
        return False, "the page does not list this id" if not found else "the page lists this id more than once"
    name = found[0][0][0]
    if not name or found[0][1] or sum(row[0][0] == name for row in endpoints) != 1:
        return False, "the name of this id is struck out or not unique on the page"
    names = {name, name.removesuffix(" Free")}
    if any(row[0][0] in names for row in deprecated):
        return False, f"the page lists {name} as deprecated"
    priced = [row for row in prices if row[0][0] == name]
    if len(priced) != 1:
        return False, f"the price table does not list {name} exactly once"
    cells, struck = priced[0]
    # A dash in a cached column means the model has no such price.
    if struck or cells[1:3] != ("Free", "Free") or any(cell not in ("Free", "-") for cell in cells[3:]):
        return False, f"the price table does not show {name} as free: {', '.join(cells[1:])[:80]}"
    if any(name in text for text in privacy):
        return False, f"the privacy section lists an exception for {name}"
    said = [(text, mark) for section, text, mark in page.items if section == "free-models" and text.startswith(f"{name} ")]
    if len(said) != 1 or said[0][1] or not re.fullmatch(STATEMENT.format(name=re.escape(name)), said[0][0]):
        return False, f"the page does not state zero retention and no training for {name}"
    return True, f"{name} is listed as free, with zero retention and no training"


def parse(text: str) -> Page:
    page = Page()
    page.feed(text)
    page.close()
    return page


def allowed_url(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    return parts.scheme == "https" and parts.netloc == HOST


class SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_url(newurl):
            raise ValueError("the page redirects to another host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch() -> str:
    request = urllib.request.Request(URL, headers={"User-Agent": AGENT, "Accept": "text/html"})
    with urllib.request.build_opener(SameHost).open(request, timeout=TIMEOUT_S) as reply:
        body = reply.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("the page is larger than expected")
    return body.decode("utf-8")


def log(line: str) -> None:
    path = orchestrate.home() / "free_models.log"
    old = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []
    path.write_text("\n".join([*old, f"{orchestrate.now()} {line}"][-LOG_LINES:]) + "\n", encoding="utf-8")


def write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    orchestrate._retry_busy(lambda: os.replace(tmp, path))


def read_local() -> tuple[bytes, dict]:
    path = orchestrate.home() / "local.yml"
    raw = path.read_bytes() if path.exists() else b""
    data = yaml.safe_load(raw.decode("utf-8-sig")) or {}
    if not isinstance(data, dict) or not isinstance(data.get("free_models") or [], list):
        raise ValueError("local.yml does not have the expected shape")
    return raw, data


def entries(data: dict) -> list[dict]:
    return [item for item in data.get("free_models") or [] if isinstance(item, dict) and isinstance(item.get("id"), str)]


def due(items: list[dict], days: int, today: dt.date) -> bool:
    for item in items:
        if not item["id"].startswith(PREFIX):
            continue
        try:
            age = (today - dt.date.fromisoformat(str(item.get("checked")))).days
        except ValueError:
            return True
        if days - age <= DUE_DAYS:
            return True
    return False


def tried_lately(stamp: Path) -> bool:
    try:
        last = dt.datetime.fromisoformat(stamp.read_text(encoding="utf-8").strip())
        return dt.datetime.now(dt.timezone.utc) - last < dt.timedelta(hours=RETRY_HOURS)
    except (OSError, ValueError, TypeError):
        return False


def renew(dry_run: bool = False, if_due: bool = False) -> int:
    try:
        _, data = read_local()
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"nothing changed: local.yml cannot be read ({type(error).__name__})")
        return 1
    if not entries(data):
        print("nothing to renew: local.yml has no free_models")
        return 0
    today = dt.date.today()
    if if_due:
        stamp = orchestrate.home() / "free_models.attempt"
        if not due(entries(data), orchestrate.policy()["limits"]["free_recheck_days"], today) or tried_lately(stamp):
            return 0
        if not dry_run:  # written before the request, so a failure also waits a day
            write_atomic(stamp, orchestrate.now().encode("utf-8"))
    try:
        page = parse(fetch())
        raw, data = read_local()  # read again: the owner may have changed it during the request
    except Exception as error:  # noqa: BLE001 (any failure leaves every entry as it was)
        message = f"nothing changed: {type(error).__name__}: {str(error)[:200]}"
        print(message)
        if not dry_run:
            log(message)
        return 1
    renewed = []
    for item in entries(data):
        ok, why = judge(page, item["id"])
        verb = ("would renew" if dry_run else "renewed") if ok else "unchanged"
        line = f"{verb} {item['id']}: {why}"
        print(line)
        if not dry_run:
            log(line)
        if ok:
            item.update(checked=today.isoformat(), source=URL, by="auto")
            renewed.append(item["id"])
    if renewed and not dry_run:
        path = orchestrate.home() / "local.yml"
        write_atomic(path.with_name("local.yml.bak"), raw)
        write_atomic(path, yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8"))
    return 0


def main(argv: list[str] | None = None) -> int:
    console.safe_output()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser("renew", help="renew the free_models entries the official page supports")
    cmd.add_argument("--dry-run", action="store_true", help="say what would change and write nothing")
    cmd.add_argument("--if-due", action="store_true",
                     help=f"only when an entry expires within {DUE_DAYS} days, at most once every {RETRY_HOURS} hours")
    args = parser.parse_args(argv)
    return renew(args.dry_run, args.if_due)


if __name__ == "__main__":
    sys.exit(main())
