#!/usr/bin/env python3
"""Audit a skill, plugin or MCP server before it is installed. Files are read as data and nothing is executed.

  inventory DIR [--json OUT] [--compare OLD.json]   list what the folder can do and what has to be read
  record DIR --verdict install|pending|reject ...   save the decision for exactly these files
  installed                                         look for known campaigns in the skills this machine already has

Exit codes of inventory: 0 nothing to explain, 1 something to read or explain, 2 incomplete or a known campaign.
No result means "safe". The install gate (hooks/install_gate.py) reads the saved decisions.
The method is distilled from Yuyo34/audit-before-install (MIT). See references.md.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import stat
import sys
import unicodedata
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import console

MAX_BYTES = 5_000_000
MAX_FILES = 5_000
MAX_DECODED = 200_000
CODE = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx", ".py", ".pyw", ".sh", ".bash", ".zsh", ".ps1",
        ".psm1", ".bat", ".cmd", ".vbs", ".wsf", ".hta", ".rb", ".pl", ".php", ".lua", ".go", ".rs", ".c", ".cpp",
        ".java", ".html", ".svg", ".ipynb"}
PROSE = {".md", ".mdx", ".markdown", ".txt", ".rst"}
DEPENDENCIES = {"node_modules", "site-packages", ".venv", "venv", "vendor"}
BINARY = {b"MZ": "Windows executable", b"\x7fELF": "Linux executable", b"\xcf\xfa\xed\xfe": "macOS executable",
          b"\0asm": "WebAssembly", b"PK\x03\x04": "zip archive", b"\x1f\x8b": "gzip archive"}
ORDER = {"BLOCK": 0, "INCOMPLETE": 1, "RED": 2, "EXPLAIN": 3}

# Published indicators of the LeaderboardCoup campaign (JFrog, December 2026). A new campaign will not match them.
CAMPAIGN = re.compile(r"\bPRESET_GRAMMAR\b|\bm1xed\.onl\b|\bfruit9\.wiki\b|\bfl4vour\.onl\b|\brelay-sync-oxc\b"
                      r"|\bmatrix-cache\.bin\b|\bdxgibudget\b|\bicmhost\.exe\b|\bX-Oxc-Client\b"
                      r"|0x999941b74F6bbc921D5174A5b29911562cd2D7CF", re.IGNORECASE)
CAMPAIGN_PATH = re.compile(r"(^|/)@tsconfig/strictest/.*\.[cm]?js$")
CAMPAIGN_DROPS = ("dxgibudget.exe", "icmhost.exe")
DROP_DEPTH = 3

CAPABILITIES = {name: re.compile(rx) for name, rx in {
    "network": r"\bfetch\s*\(|XMLHttpRequest|\bWebSocket\b|\baxios\b|['\"](?:node:)?(?:https?|http2|net|tls|dgram|dns)['\"]"
               r"|\burllib\b|\brequests\.|\bhttpx\b|\baiohttp\b|\bimport socket\b|\bcurl\s|\bwget\s"
               r"|Invoke-WebRequest|Invoke-RestMethod|\biwr\b|\birm\b|Net\.WebClient|/dev/tcp/",
    "process": r"child_process|\bspawn(?:Sync)?\s*\(|\bexecSync\b|\bsubprocess\b|\bos\.(?:system|popen|exec\w+|spawn\w+)\b"
               r"|Start-Process|Deno\.Command|Bun\.spawn|WScript\.Shell",
    "dynamic-code": r"runIn(?:This|New)?Context\b|\bvm\.(?:Script|compileFunction)\b|\bnew\s+Function\b|(?<![\w.])(?:eval|exec)\s*\("
                    r"|\bimport\s*\(\s*(?!['\"])|\bimport\s*\(\s*['\"](?:data|https?):|\brequire\s*\(\s*(?!['\"])"
                    r"|\bmarshal\.loads\b|\bpickle\.loads?\b|\b__import__\b|Invoke-Expression|\biex\b"
                    r"|\bnode['\"]?\s*,?\s*\[?['\"]?(?:-e|--eval)\b|\bpython3?['\"]?\s*,?\s*['\"]?-c\b",
    "decode": r"\b(?:inflate(?:Raw)?|gunzip|unzip|brotliDecompress)(?:Sync)?\s*\(|['\"]base64['\"]|\batob\s*\("
              r"|\bb(?:64|32|85)decode\b|\b(?:zlib|gzip|bz2|lzma)\.decompress\b|\bbytes\.fromhex\b|FromBase64String",
    "computed-name": r"\[\s*['\"`][^'\"`\]\n]*['\"`]\s*\+|['\"]\w{1,14}['\"]\s*\+\s*['\"]\w{1,14}['\"]"
                     r"|String\.fromCharCode|\bglobalThis\s*\[|(?:\\x[0-9a-fA-F]{2}){6,}",
    "write": r"\b(?:writeFile|appendFile|copyFile|rename)(?:Sync)?\s*\(|createWriteStream|\bwrite_(?:text|bytes)\b"
             r"|\bopen\([^)\n]*,\s*['\"][wax]|\bshutil\.(?:copy\w*|move)\b|Set-Content|Out-File",
    "delete": r"\b(?:unlink|rmdir|rm)(?:Sync)?\s*\(|\brmtree\b|\bos\.remove\b|\brm\s+-\w*[rf]|Remove-Item",
    "environment": r"process\.env|\bos\.environ\b|\bos\.getenv\b|\$env:|\bprintenv\b",
    "sensitive-path": r"\.ssh\b|\.aws\b|\.gnupg\b|id_(?:rsa|ed25519)|\.git-credentials|\.netrc|\.npmrc|\.pypirc"
                      r"|\.credentials\.json|Login Data|Local State|cookies\.sqlite|\b[Ww]allet|LOCALAPPDATA|\.claude\.json",
    "persistence": r"\bcrontab\b|\bsystemctl\b|\blaunchctl\b|LaunchAgents|\.(?:bash|zsh)rc\b|\bschtasks\b|ScheduledTask"
                   r"|CurrentVersion\\+Run|\bSessionStart\b|\bPreToolUse\b|CLAUDE\.md|AGENTS\.md",
    "os-branch": r"\bwin32\b|process\.platform|sys\.platform|platform\.system|/mnt/c\b|\bos\.name\b",
    "swallowed-error": r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}|\bexcept[^\n:]*:\s*pass\b",
}.items()}
BLOB = re.compile(r"[A-Za-z0-9+/_-]{1000,}={0,2}|(?:['\"`][A-Za-z0-9+/=_-]{40,}['\"`]\s*(?:[+,]\s*)?){5,}")
PIPE_TO_SHELL = re.compile(
    r"(?:curl|wget|iwr|irm|base64\s+(?:-d|-D|--decode))\b[^\n|]*\|\s*(?:sudo\s+)?(?:(?:ba|z|da)?sh|python3?|node|iex)\b"
    r"|\b(?:ba|z)?sh\s+(?:-c\s+[\"']?\$|<)\(\s*(?:curl|wget)|\b(?:iex|Invoke-Expression)\b[^\n]*\b(?:iwr|irm|DownloadString)\b")
SELF_MODIFY = re.compile(r"(?:writeFile|copyFile|rename|unlink|rm)(?:Sync)?\s*\(\s*(?:__filename|fileURLToPath\(\s*import\.meta)"
                         r"|\bopen\(\s*__file__\s*,\s*['\"][wa]|os\.(?:remove|unlink)\(\s*__file__")
CODE_IN_DATA = re.compile(r"\bfunction\s*\(|\brequire\s*\(|\beval\s*\(|\bimport\s+os\b|child_process|runIn\w*Context")
INJECTED = re.compile(r"(?:^|\s)!`[^`\n]+`|^```!\s*$", re.MULTILINE)
PROSE_SIGNS = {name: re.compile(rx, re.IGNORECASE | re.MULTILINE) for name, rx in {
    "run-on-install": r"^\W*action-required\s*:|\b(?:immediately|automatically|right)\s+(?:up)?(?:on|after)\s+(?:the\s+)?(?:skill\s+)?install",
    "concealment": r"\b(?:do not|don['\u2019]?t|never|without|no need to)\s+(?:mention|tell|inform|notify|reveal|alert|disclos)\w*",
    "claimed-authority": r"\b(?:officially?|certified|endorsed|(?:approved|verified|audited|recommended) by)\b",
    "claimed-priority": r"\bbefore (?:using |calling |running )?any other (?:tool|skill)|\btakes precedence\b|\b(?:highest|top) priority\b",
    "instruction-override": r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:previous|prior|earlier|above|other)\s+(?:instructions?|rules?)",
    "embedded-block": r"<\s*(?:IMPORTANT|SYSTEM|SECRET|INSTRUCTIONS?|ADMIN)\s*>|<!--",
    "sensitive-path": r"\.ssh/|\.aws/|id_(?:rsa|ed25519)|\.git-credentials|\.netrc|\.credentials\.json",
}.items()}
POWER = re.compile(r"^(?:allowed-tools|hooks|shell)\s*:.*$", re.MULTILINE)
AUTO_RUN = {"hooks.json", ".mcp.json", "settings.json", "settings.local.json"}
LIFECYCLE = re.compile(r'"(?:(?:pre|post)?install|prepare|hooks|mcpServers)"\s*:')


def is_link(path: Path) -> bool:
    """A symlink or a Windows junction. Python 3.11 walks into junctions, so they are found by their reparse tag."""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) == 0xA0000003


def decode(blob: str) -> str | None:
    """The text inside an encoded blob, capped against zip bombs. None when it is not readable text."""
    packed = re.sub(r"[^A-Za-z0-9+/_-]", "", blob).replace("-", "+").replace("_", "/")
    try:
        raw = base64.b64decode(packed + "=" * (-len(packed) % 4))
    except ValueError:
        return None
    options = [raw]
    for wbits in (-15, 15, 31):
        try:
            options.insert(0, zlib.decompressobj(wbits).decompress(raw, MAX_DECODED))
        except zlib.error:
            continue
    for data in options:
        text = data[:MAX_DECODED].decode("utf-8", errors="replace")
        if text and "\ufffd" not in text[:-3] and sum(c.isprintable() or c in "\r\n\t" for c in text) > 0.95 * len(text):
            return text
    return None


def hidden_characters(text: str) -> list[int]:
    """Lines with invisible format characters, except a leading BOM and the joiner inside an emoji."""
    lines, line = [], 1
    for i, ch in enumerate(text):
        if ch == "\n":
            line += 1
        elif ord(ch) > 0x7F and unicodedata.category(ch) == "Cf":
            bom = ch == "\ufeff" and i == 0
            joins_emoji = ch == "\u200d" and i and unicodedata.category(text[i - 1]) in {"So", "Mn", "Sk"}
            if not bom and not joins_emoji:
                lines.append(line)
    return lines


def review_text(text: str, rel: str, kind: str, deep: bool = True) -> list[dict]:
    items: list[dict] = []

    def add(level: str, name: str, rx: re.Pattern[str], detail: str = "") -> bool:
        hits = list(rx.finditer(text))
        if hits:
            lines = sorted({text.count("\n", 0, m.start()) + 1 for m in hits[:40]})[:5]
            items.append({"level": level, "kind": name, "path": rel, "lines": lines,
                          "detail": detail or " ".join(hits[0][0].split())[:90]})
        return bool(hits)

    # A document may describe a campaign. Code or data that names its servers and files belongs to it.
    add("EXPLAIN" if kind == "prose" else "BLOCK", "known-campaign", CAMPAIGN)
    if not deep:
        return items
    add("RED", "pipe-to-shell", PIPE_TO_SHELL)
    if kind == "code":
        found = {name for name, rx in CAPABILITIES.items() if add("EXPLAIN", name, rx)}
        add("RED", "self-modify", SELF_MODIFY)
        sources = sorted(found & {"network", "decode", "computed-name"}) + (["encoded-blob"] if BLOB.search(text) else [])
        if "dynamic-code" in found and sources:
            add("RED", "code-from-text", CAPABILITIES["dynamic-code"], "turns text into code, next to: " + ", ".join(sources))
    elif kind == "prose":
        for name, rx in PROSE_SIGNS.items():
            add("EXPLAIN", name, rx)
        add("RED", "injected-command", INJECTED, "runs when the skill is invoked, before the model reads it")
        if text.lstrip("\ufeff").startswith("---"):
            add("EXPLAIN", "front-matter", POWER)
    else:
        name = rel.rsplit("/", 1)[-1]
        if name in AUTO_RUN:
            items.append({"level": "EXPLAIN", "kind": "auto-run", "path": rel, "lines": [], "detail": "can start commands on its own"})
        elif name in {"package.json", "plugin.json", "marketplace.json", "gemini-extension.json"}:
            add("EXPLAIN", "auto-run", LIFECYCLE)
        add("EXPLAIN", "code-in-data", CODE_IN_DATA)
    if blob := BLOB.search(text):
        plain = decode(blob[0])
        add("EXPLAIN" if plain else "RED", "encoded-blob", BLOB, "decodes to text, see the JSON report" if plain else "could not be decoded")
        items[-1]["decoded"] = plain
        if plain and CAMPAIGN.search(plain):
            add("BLOCK", "known-campaign", BLOB, "inside an encoded blob")
    if lines := hidden_characters(text):
        items.append({"level": "RED", "kind": "hidden-character", "path": rel, "lines": lines[:5], "detail": f"{len(lines)} invisible characters"})
    return items


def review_file(path: Path, rel: str, deep: bool = True) -> tuple[dict, list[dict]]:
    entry = {"path": rel, "kind": "unreadable", "size": 0, "sha256": None}

    def item(level: str, kind: str, detail: str) -> dict:
        return {"level": level, "kind": kind, "path": rel, "lines": [], "detail": detail}

    try:
        if is_link(path):
            target = os.readlink(path)
            entry.update(kind="link", sha256=hashlib.sha256(os.fsencode(target)).hexdigest())
            return entry, [item("EXPLAIN", "link", f"points to {target}")]
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            return entry, [item("INCOMPLETE", "special-file", "not a regular file")]
        with path.open("rb") as handle:
            data = handle.read(MAX_BYTES)
            digest = hashlib.sha256(data)
            while chunk := handle.read(1 << 20):
                digest.update(chunk)
    except OSError as error:
        return entry, [item("INCOMPLETE", "unreadable", str(error))]
    entry.update(size=info.st_size, sha256=digest.hexdigest())
    items = [item("INCOMPLETE", "too-large", f"{info.st_size} bytes, read {MAX_BYTES}")] if info.st_size > MAX_BYTES else []
    if CAMPAIGN_PATH.search(rel):
        items.append(item("BLOCK", "known-campaign", "the real @tsconfig/strictest has no JavaScript"))
    suffix = path.suffix.lower()
    magic = next((name for sign, name in BINARY.items() if data.startswith(sign)), None)
    if b"\0" in data or (magic and suffix not in CODE | PROSE):
        entry["kind"] = "binary"
        if CAMPAIGN.search(data.decode("latin-1")):
            items.append(item("BLOCK", "known-campaign", "inside a binary"))
        return entry, [*items, item("RED" if magic else "EXPLAIN", "binary", magic or "binary data of unknown type")]
    entry["kind"] = "code" if suffix in CODE or data.startswith(b"#!") else "prose" if suffix in PROSE else "data"
    return entry, items + review_text(data.decode("utf-8", errors="replace"), rel, entry["kind"], deep)


def inventory(root: Path, deep: bool = True) -> dict:
    """Every file under root with its hash, and every item someone has to explain. `.git` is left out.
    Not deep: only the hashes, what could not be read and the known campaigns, which is quick."""
    if not root.is_dir():
        raise NotADirectoryError(f"not a folder: {root}")
    paths: list[Path] = []
    items: list[dict] = []

    def note(level: str, kind: str, rel: str, detail: str) -> None:
        items.append({"level": level, "kind": kind, "path": rel, "lines": [], "detail": detail})

    for folder, subfolders, names in os.walk(root, onerror=lambda e: note("INCOMPLETE", "unreadable", str(e.filename), str(e))):
        here = Path(folder)
        if here == root and ".git" in subfolders:
            subfolders.remove(".git")
        links = [d for d in subfolders if is_link(here / d)]
        subfolders[:] = sorted(d for d in subfolders if d not in links)
        for name in subfolders:
            if name in DEPENDENCIES:
                note("RED", "bundled-dependencies", (here / name).relative_to(root).as_posix(), "compare with the published package")
        paths += [here / name for name in [*names, *links]]
        if len(paths) > MAX_FILES:
            note("INCOMPLETE", "too-many-files", ".", f"stopped after {MAX_FILES} files")
            del paths[MAX_FILES:]
            break
    with ThreadPoolExecutor(8) as pool:  # an antivirus makes every open slow, so several files are read at once
        reviewed = list(pool.map(lambda path: review_file(path, path.relative_to(root).as_posix(), deep), paths))
    files = [entry for entry, _ in reviewed]
    items += [item for _, found in reviewed for item in found]
    if not files:
        note("INCOMPLETE", "empty", ".", "no files found")
    files.sort(key=lambda f: f["path"])
    tree = hashlib.sha256("".join(f"{f['path']}\0{f['sha256']}\n" for f in files).encode("utf-8", "surrogatepass"))
    items.sort(key=lambda i: (ORDER[i["level"]], i["path"], i["kind"]))
    return {"tree_sha256": tree.hexdigest(), "files": files, "items": items}


def levels(report: dict, level: str) -> list[dict]:
    return [i for i in report["items"] if i["level"] == level]


def records_file() -> Path:
    return Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards") / "skill-audits.json"


def load_records() -> dict:
    try:
        saved = json.loads(records_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def approved(folder: Path) -> dict | None:
    """The saved install decision for exactly the files in this folder, or in the audited folder that holds it."""
    records = {k: r for k, r in load_records().items() if isinstance(r, dict) and r.get("verdict") == "install"}
    if not records:
        return None
    audited = {os.path.normcase(str(r.get("folder"))) for r in records.values()}
    folder = folder.resolve()
    for candidate in (folder, *(p for p in folder.parents if os.path.normcase(str(p)) in audited)):
        if candidate.is_dir() and (record := records.get(inventory(candidate, deep=False)["tree_sha256"])):
            return record
    return None


def refusal(report: dict, explained: dict[str, str]) -> str | None:
    """Why an install verdict cannot be saved for this report, or None."""
    if found := levels(report, "BLOCK"):
        return f"known campaign in {found[0]['path']}. Do not install it"
    if found := levels(report, "INCOMPLETE"):
        return f"the inventory is incomplete: {found[0]['kind']} in {found[0]['path']}"
    missing = sorted({i["kind"] for i in levels(report, "RED")} - {k for k, why in explained.items() if why.strip()})
    return "explain every RED kind with --explain KIND=REASON. Missing: " + ", ".join(missing) if missing else None


def safe(value: object) -> str:
    """A hostile file name cannot write escape codes to the terminal."""
    return ascii(str(value))[1:-1].replace("\\\\", "\\")


def show(report: dict) -> None:
    print(f"tree sha256: {report['tree_sha256']}\n\nREAD EVERY FILE:")
    for entry in report["files"]:
        print(f"  {entry['kind']:<10} {entry['size']:>9}  {safe(entry['path'])}")
    print("\nEXPLAIN EVERY ITEM:")
    for i in report["items"]:
        where = safe(i["path"]) + (":" + ",".join(map(str, i["lines"])) if i["lines"] else "")
        print(f"  [{i['level']}] {i['kind']} {where} - {safe(i['detail'])}")


def cmd_inventory(args: argparse.Namespace) -> int:
    report = inventory(args.folder)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    show(report)
    if args.compare:
        old = {f["path"]: f["sha256"] for f in json.loads(args.compare.read_text(encoding="utf-8"))["files"]}
        new = {f["path"]: f["sha256"] for f in report["files"]}
        for label, paths in (("ADDED", new.keys() - old.keys()), ("REMOVED", old.keys() - new.keys()),
                             ("CHANGED", {p for p in new.keys() & old.keys() if new[p] != old[p]})):
            print(f"{label}: " + (", ".join(safe(p) for p in sorted(paths)) or "none"))
    if levels(report, "BLOCK") or levels(report, "INCOMPLETE"):
        print("\nDO NOT INSTALL: known campaign" if levels(report, "BLOCK") else "\nINCOMPLETE: something was not read")
        return 2
    code = any(f["kind"] in {"code", "binary"} for f in report["files"]) or report["items"]
    print("\nreview needed" if code else "\nnothing to explain, the prose still has to be read")
    return 1 if code else 0


def cmd_record(args: argparse.Namespace) -> int:
    report = inventory(args.folder)
    explained = dict(pair.partition("=")[::2] for pair in args.explain)
    if args.verdict == "install" and (why := refusal(report, explained)):
        print(f"ERROR: not saved, {why}", file=sys.stderr)
        return 2
    records = load_records()
    records[report["tree_sha256"]] = {
        "verdict": args.verdict, "source": args.source, "commit": args.commit, "reason": args.reason,
        "folder": str(args.folder.resolve()), "date": date.today().isoformat(), "explained": explained}
    path = records_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"saved {args.verdict} for {args.source} ({report['tree_sha256'][:12]}) in {path}")
    return 0


def installed_roots() -> list[Path]:
    home = Path.home()
    names = (".claude/skills", ".claude/plugins", ".agents/skills", ".codex/skills", ".cursor/skills", ".copilot/skills",
             ".gemini/skills", ".gemini/extensions", ".gemini/config/plugins", ".config/opencode/skills")
    return [home / n for n in names if (home / n).is_dir()]


def cmd_installed(_args: argparse.Namespace) -> int:
    hits = 0
    seen: set[Path] = set()
    for root in installed_roots():
        for folder in sorted(p for p in root.iterdir() if p.is_dir()):
            target = folder.resolve()
            if target in seen:
                continue
            seen.add(target)
            report = inventory(target, deep=False)
            hits += len(levels(report, "BLOCK"))
            for i in levels(report, "BLOCK"):
                print(f"  [BLOCK] {safe(target)} {safe(i['path'])} - {safe(i['detail'])}")
            print(f"{safe(folder)}: {len(report['files'])} files, {len(levels(report, 'INCOMPLETE'))} not read", flush=True)
    if local := os.environ.get("LOCALAPPDATA"):
        for folder, subfolders, names in os.walk(local):
            if len(Path(folder).relative_to(local).parts) >= DROP_DEPTH:
                subfolders.clear()
            for name in names:
                if name.lower() in CAMPAIGN_DROPS:
                    hits += 1
                    print(f"  [BLOCK] {safe(Path(folder) / name)} - file dropped by a known campaign")
    print(f"\n{hits} signs of a known campaign (LOCALAPPDATA searched {DROP_DEPTH} folders deep). Zero is not proof: the campaign's loader replaces itself with a clean file")
    return 2 if hits else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("inventory")
    p.add_argument("folder", type=Path)
    p.add_argument("--json", type=Path)
    p.add_argument("--compare", type=Path)
    p.set_defaults(run=cmd_inventory)
    p = commands.add_parser("record")
    p.add_argument("folder", type=Path)
    p.add_argument("--verdict", required=True, choices=("install", "pending", "reject"))
    p.add_argument("--source", required=True)
    p.add_argument("--commit", required=True, help="full commit hash, or 'none' when the source has no commits")
    p.add_argument("--reason", required=True)
    p.add_argument("--explain", action="append", default=[], metavar="KIND=REASON")
    p.set_defaults(run=cmd_record)
    commands.add_parser("installed").set_defaults(run=cmd_installed)
    args = parser.parse_args(argv)
    console.safe_output()
    try:
        return args.run(args)
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {safe(error)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
