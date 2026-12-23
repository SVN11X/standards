#!/usr/bin/env python3
"""PreToolUse hook: no third-party skill, plugin or MCP server is installed before someone audited it.

A skill is text an agent obeys and code it runs with the owner's permissions, and a "Safe" badge has been wrong before.
Installing from a remote source is denied, because the download is not the copy that was read. Installing a local folder
asks the owner when `skill_audit.py record` saved an install verdict for exactly those files, and is denied otherwise.
Plugins and MCP servers ask the owner. The owner's own repositories pass.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

OWNER = "svn11x"
OWNED = re.compile(rf"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/|github:)?{OWNER}/[\w.-]+(?:[/@#].*)?$", re.IGNORECASE)
RELEVANT = re.compile(r"skill|plugin|extension|\bmcp\b|\.(?:claude|agents|codex|cursor|gemini|copilot|opencode)\b", re.IGNORECASE)
AGENT_DIR = re.compile(r"(?:^|/)(?:\.(?:claude|agents|codex|cursor|gemini|copilot|opencode)/(?:config/)?"
                       r"|\.config/(?:opencode|agents)/)(?:skills|plugins|extensions|agents|commands)(?:/|$)", re.IGNORECASE)
HEREDOC = re.compile(r"^(?P<line>[^\n]*?)<<-?\s*(?P<q>['\"]?)(?P<tag>\w+)(?P=q)(?P<rest>[^\n]*)\n.*?^\s*(?P=tag)\s*$", re.MULTILINE | re.DOTALL)
HERE_STRING = re.compile(r"@(['\"])\s*\n.*?\n\1@", re.DOTALL)
SHELLS = {"bash", "sh", "zsh", "powershell", "pwsh", "cmd"}
PREFIXES = {"sudo", "env", "command", "time", "nohup", "exec", "call", "&"}
INSTALLERS = {"skills", "add-skill", "openskills"}
COPIES = {"cp", "mv", "copy", "move", "xcopy", "robocopy", "rsync", "ln", "copy-item", "cpi", "move-item", "mi"}
FETCHES = {"curl", "wget", "iwr", "invoke-webrequest", "tar", "unzip", "expand-archive", "7z"}
FETCH_TARGETS = {"-o", "--output", "-outfile", "-c", "--directory", "-d", "-destinationpath", "--output-dir", "-p"}
AUDIT = ("Use the audit-before-install skill: download it to a new folder outside every agent folder, read it, save the "
         "verdict with skill_audit.py record, and install that same folder.")


def split(command: str) -> list[list[str]]:
    """The simple commands in a line, as words. Quotes are removed and backslashes stay, since Windows paths use them."""
    command = re.sub(r"[\\`]\r?\n", " ", command)
    command = HERE_STRING.sub("''", command)
    command = HEREDOC.sub(lambda m: m[0] if re.search(r"\b(?:ba|z)?sh\s*$", m["line"].strip()) else m["line"] + m["rest"], command)
    commands: list[list[str]] = [[]]
    word, quote, open_word = "", "", False
    for ch in command + "\n":
        if quote:
            if ch == quote:
                quote = ""
            else:
                word += ch
        elif ch in "'\"":
            quote, open_word = ch, True
        elif ch in " \t\r\n;|&()" or (ch in "{}" and not word):  # the braces of ${HOME} belong to the word
            if word or open_word:
                commands[-1].append(word)
            word, open_word = "", False
            if ch in "\n;|&(){}" and commands[-1]:
                commands.append([])
        else:
            word += ch
    return [words for words in commands if words]


def program(word: str) -> str:
    return re.sub(r"\.(?:exe|cmd|bat|ps1)$", "", word.replace("\\", "/").rsplit("/", 1)[-1].lower())


def expand(text: str, values: dict[str, str]) -> str:
    home = str(Path.home())
    known = {"home": home, "userprofile": home, **values}
    text = re.sub(r"\$\{?(?:env:)?(\w+)\}?|%(\w+)%", lambda m: known.get((m[1] or m[2]).lower(), m[0]), text)
    if text == "~" or text.startswith(("~/", "~\\")):
        text = home + text[1:]
    if os.name == "nt" and (drive := re.match(r"^/([a-zA-Z])(?=/|$)", text)):
        text = f"{drive[1]}:{text[2:] or '/'}"
    return text


def owned(source: str) -> bool:
    return bool(OWNED.match(source))


def git(folder: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(folder), *args], check=False, capture_output=True, text=True, encoding="utf-8", timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def own_work(folder: Path) -> bool:
    """A folder committed in one of the owner's repositories. A download dropped inside one is untracked, so it is not."""
    return (owned(git(folder, "remote", "get-url", "origin")) and bool(git(folder, "ls-files", "."))
            and not git(folder, "ls-files", "--others", "--exclude-standard", "."))


def audit_record(folder: Path) -> dict | None:
    folders = [Path(__file__).resolve().parents[1] / "scripts"]
    if root := os.environ.get("CLAUDE_PLUGIN_ROOT"):
        folders.append(Path(root) / "skills" / "repo-setup" / "standard" / "scripts")
    scripts = next((f for f in folders if (f / "skill_audit.py").is_file()), None)
    if scripts is None:
        return None
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import skill_audit
    return skill_audit.approved(folder)


def judge(source: str, here: str) -> tuple[str, str] | None:
    """What to do with one source of a skill: a folder on this machine or something remote."""
    if owned(source) and not Path(here, source).exists():
        return None
    folder = Path(here, source)
    if not folder.exists():
        return "deny", f"{source} is a remote source nobody audited, and a new download is not the copy someone read. {AUDIT}"
    if folder.is_file():
        return "ask", f"This puts {folder.name} in an agent folder, where an agent obeys it. The owner decides."
    if AGENT_DIR.search(str(folder.resolve()).replace("\\", "/")) or own_work(folder):
        return None
    if record := audit_record(folder):
        return "ask", (f"Audited on {record.get('date')} from {record.get('source')} at {str(record.get('commit'))[:12]}: "
                       f"{record.get('reason')} The owner decides.")
    return "deny", f"{source} has no install verdict for the files it holds now. {AUDIT}"


def positionals(words: list[str], valued: tuple[str, ...] = ()) -> list[str]:
    out, skip = [], False
    for word in words:
        if skip:
            skip = False
        elif word.startswith("-"):
            skip = word.lower() in valued
        else:
            out.append(word)
    return out


def option(words: list[str], *names: str) -> str | None:
    lowered = [w.lower() for w in words]
    return next((words[i + 1] for i, w in enumerate(lowered[:-1]) if w in names), None)


def installer(words: list[str]) -> list[str] | None:
    """The words after the name of a skill installer, run directly or through npx and its relatives."""
    name, rest = program(words[0]), words[1:]
    if name in {"npm", "pnpm", "yarn", "bun"} and rest and rest[0].lower() in {"dlx", "exec", "x"}:
        name, rest = "npx", rest[1:]
    if name in {"npx", "bunx", "pnpx"}:
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in {"-p", "--package"} else rest[1:]
        if not rest:
            return None
        name, rest = re.sub(r"(?<=.)@.*$", "", rest[0].lower()), rest[1:]
    if name not in INSTALLERS:
        return None
    return ["add", *rest] if name == "add-skill" else rest


def check(words: list[str], here: str) -> tuple[str, str] | None:
    name, rest = program(words[0]), words[1:]
    if (args := installer(words)) is not None:
        plain = positionals(args, ("-a", "--agent", "-s", "--skill"))
        if plain and plain[0].lower() in {"add", "a", "install", "i", "use"} and len(plain) > 1:
            return judge(plain[1], here)
        if plain and plain[0].lower() in {"update", "upgrade", "experimental_install", "experimental_sync"}:
            return "ask", "This replaces installed skills with new files nobody audited. The owner decides."
        return None
    if name in {"claude", "gemini", "codex", "opencode", "agy"}:
        plain = [w.lower() for w in positionals(rest)]
        if plain[:1] == ["mcp"] and plain[1:2] and plain[1].startswith("add"):
            return "ask", ("This adds an MCP server, whose tools and descriptions an agent will trust. Audit it with the "
                           "audit-before-install skill and pin its version. The owner decides.")
        if name == "gemini" and plain[:1] and plain[0] in {"extensions", "extension", "skills"} and plain[1:2] == ["install"]:
            return judge(positionals(rest)[2], here) if len(plain) > 2 else None
        if plain[:1] and plain[0] in {"plugin", "plugins"} and {"install", "i", "add", "update"} & set(plain[1:3]):
            target = plain[-1]
            if owned(target) or target == OWNER or target.endswith("@" + OWNER):
                return None
            return "ask", f"This installs or updates {target}, third-party code with hooks and skills. {AUDIT} The owner decides."
        return None
    if name == "git":
        base = str(Path(here, rest[rest.index("-C") + 1])) if "-C" in rest[:-1] else here
        plain = positionals(rest, ("-c", "-b", "--branch", "--depth", "--origin", "-o"))
        if plain[:1] == ["clone"] and len(plain) > 1:
            target = Path(base, plain[2]) if len(plain) > 2 else Path(base)
            if in_agent_dir(target):
                return judge(plain[1], base)
        return None
    if name in COPIES:
        plain = positionals(rest, ("-destination", "-path", "-literalpath", "-t", "--target-directory", "-filter", "-exclude"))
        target = option(rest, "-destination", "-t", "--target-directory")
        named = option(rest, "-path", "-literalpath")
        if target is None and plain:
            target = plain.pop(1) if name == "robocopy" and len(plain) > 1 else plain.pop()
        return worst(judge(source, here) for source in ([named] if named else plain)) if target and in_agent_dir(Path(here, target)) else None
    if name in {"new-item", "ni"} and (source := option(rest, "-target", "-value")):
        target = option(rest, "-path") or next(iter(positionals(rest, ("-itemtype", "-target", "-value", "-name"))), "")
        return judge(source, here) if in_agent_dir(Path(here, target)) else None
    if name == "mklink":
        plain = [w for w in rest if not re.fullmatch(r"/[a-zA-Z]", w)]
        return judge(plain[1], here) if len(plain) > 1 and in_agent_dir(Path(here, plain[0])) else None
    if name in FETCHES:
        targets = [rest[i + 1] for i, w in enumerate(rest[:-1]) if w.lower() in FETCH_TARGETS]
        if any(in_agent_dir(Path(here, t)) for t in targets):
            return "deny", f"This writes a download straight into an agent folder. {AUDIT}"
    return None


def in_agent_dir(path: Path) -> bool:
    return bool(AGENT_DIR.search(os.path.normpath(path).replace("\\", "/")))


def worst(results) -> tuple[str, str] | None:
    found = [r for r in results if r]
    return next((r for r in found if r[0] == "deny"), found[0] if found else None)


def review(command: str, cwd: str, depth: int = 0) -> tuple[str, str] | None:
    here, values, results = cwd, {}, []
    for raw in split(command):
        words = [expand(w, values) for w in raw]
        if len(raw) > 2 and raw[0].startswith("$") and raw[1] == "=":  # PowerShell: $target = "..."
            values[raw[0][1:].lower()] = words[2]
            continue
        while words and (words[0].lower() in PREFIXES or re.match(r"^\$?\w+=", words[0])):
            if "=" in words[0]:
                key, _, value = words[0].partition("=")
                values[key.lstrip("$").lower()] = expand(value, values)
            words = words[1:]
        if not words:
            continue
        name = program(words[0])
        if name in {"cd", "pushd", "set-location", "sl"} and len(words) > 1:
            here = str(Path(here, words[-1]))
        elif name in SHELLS and depth < 3:
            plain = raw[len(raw) - len(words):]  # expanded, the /c of cmd would read as a drive
            start = next((i for i, w in enumerate(plain) if w.lower() in {"-c", "-command", "/c", "/k", "-lc"}), None)
            if start is not None:
                results.append(review(" ".join(words[start + 1:]), here, depth + 1))
        else:
            results.append(check(words, here))
    return worst(results)


def decide(data: dict) -> dict | None:
    command = (data.get("tool_input") or {}).get("command") or ""
    if not RELEVANT.search(command + " " + str(data.get("cwd") or "")):
        return None
    try:
        result = review(command, str(data.get("cwd") or os.getcwd()))
    except Exception as error:  # noqa: BLE001 (a command the gate cannot read goes to the owner, not through)
        result = ("ask", f"The install gate could not read this command ({type(error).__name__}). The owner decides.")
    if result is None:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": result[0], "permissionDecisionReason": result[1]}}


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if decision := decide(data):
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
