#!/usr/bin/env python3
"""PreToolUse hook for Bash and PowerShell commands.

Asks the owner before actions that cannot be undone or that leave the machine (merge, deploy,
force push, mass deletion, publishing secrets), and blocks a git commit while the standard check
of the repository fails. When the owner allowed merges (`orchestrate.py consent --merge when-green`),
a direct `gh pr merge` is turned to scripts/merge_when_green.py, which merges only after every check
passed. The rules live in hooks, so they hold even when the agent forgets them.
"""
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

MERGE = re.compile(r"\bgh\s+pr\s+merge\b")
ASK = [
    (r"\bgit\s+push\b[^\n]*\s(--force\b|--force-with-lease\b|-f\b)", "a force push"),
    (r"\bgit\s+reset\s+--hard\b", "discarding local changes with git reset --hard"),
    (r"\bgit\s+clean\s+-[a-z]*f", "deleting untracked files with git clean"),
    # Case matters: -d deletes only a merged branch and needs no owner, -D also deletes an unmerged one.
    (r"\bgit\s+branch\s+(?-i:-D|--delete\s+--force|--force\s+--delete)\b|\bgit\s+branch\s+(?-i:-d)\s+(?-i:-f)\b",
     "deleting a branch that may not be merged"),
    (r"\bgit\s+(filter-branch|filter-repo)\b", "rewriting history"),
    (r"\brm\s+-[a-z]*r[a-z]*f|\brm\s+-[a-z]*f[a-z]*r", "a recursive deletion"),
    (r"\bRemove-Item\b[^\n]*-Recurse", "a recursive deletion"),
    (r"\b(rmdir|rd)\s+/s\b|\bdel\s+/s\b", "a recursive deletion"),
    (r"\bwrangler\s+(deploy|publish|secret)\b", "deploying or changing secrets in Cloudflare"),
    (r"\b(npm|pnpm|yarn)\s+publish\b|\btwine\s+upload\b|\bcargo\s+publish\b", "publishing a package"),
    (r"\bgh\s+(repo|release)\s+delete\b", "deleting a repository or release"),
    (r"\bgh\s+secret\s+set\b", "changing a GitHub secret"),
    (r"\b(terraform|tofu)\s+(apply|destroy)\b|\bpulumi\s+(up|destroy)\b", "changing cloud infrastructure"),
    (r"\b(kubectl|helm)\s+(delete|uninstall)\b", "deleting cluster resources"),
    (r"\b(aws|gcloud|az)\b[^\n]*\b(delete|remove|destroy)\b", "deleting cloud resources"),
    (r"\b(DROP|TRUNCATE)\s+(TABLE|DATABASE|SCHEMA)\b", "deleting database data"),
    (r"\bgit\s+push\b[^\n]*\s\+\S", "a force push with a + refspec"),
    (r"\bollama\s+(rm|push)\b", "deleting or publishing a local model"),
    (r"\borchestrate\.py\b[^\n]*\b(consent|merge-opencode)\b", "changing what may leave the machine or the global OpenCode config"),
]
# PowerShell only: Remove-Item has aliases and takes any prefix of -Recurse. In Bash, `rm -r` keeps its own rule above.
PS_REMOVE = r"(?<!git )\b(?:Remove-Item|ri|rm|rd|rmdir|del|erase)\b"
PS_RECURSE = r"\s-r(?:e(?:c(?:u(?:r(?:s(?:e)?)?)?)?)?)?\b"
POWERSHELL_ASK = [
    (PS_REMOVE + r"[^\n;|]*" + PS_RECURSE, "a recursive deletion"),
    (r"\b(?:Get-ChildItem|gci|ls|dir)\b[^\n;|]*" + PS_RECURSE + r"[^\n;]*\|[^\n;]*" + PS_REMOVE, "a recursive deletion"),
]
COMMIT = re.compile(r"\bgit\s+commit\b")
STEALTH_CMD = re.compile(r"\b(cloakbrowser(?:-agent)?|browser-stealth)\b", re.IGNORECASE)
PRIVATE_TARGET = re.compile(
    r"(?:file://|\b(?:localhost|127\.\d{1,3}\.\d{1,3}\.\d{1,3}|0\.0\.0\.0|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"[a-z0-9-]+\.local)\b|\[::1\]|(?<![\w:])::1(?![\w:]))",
    re.IGNORECASE,
)
HEAVY_BINARY_EXTS = (".mp4", ".mov", ".blend", ".safetensors", ".pth", ".replay.json")
HEAVY_ARTIFACT_PARTS = (".cloakbrowser/", "fast/target/", ".fast/")
RENDER_FRAME_PNG = re.compile(r"(?:^|/)(?:renders?/.*\.png|frame[-_]?\d+\.png)$", re.IGNORECASE)
CODE_WRITE_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".rs", ".go")


def stealth_local_block(command: str) -> str | None:
    """Block stealth browser invocations targeting localhost, file://, *.local or RFC 1918 networks."""
    if STEALTH_CMD.search(command) and PRIVATE_TARGET.search(command):
        return ("browser-stealth is strictly blocked on localhost, file://, *.local and private RFC 1918 networks. "
                "Use standard Playwright instead.")
    return None


def _lfs_tracked_suffixes(root: Path) -> set[str]:
    attrs = root / ".gitattributes"
    if not attrs.is_file():
        return set()
    lfs: set[str] = set()
    for line in attrs.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "filter=lfs" in line and not line.strip().startswith("#"):
            token = line.strip().split()[0].lower()
            if token.startswith("*."):
                lfs.add(token[1:])
    return lfs


def heavy_artifact_gate(cwd: Path, command: str = "") -> str | None:
    """Prevent accidental git add / commit of heavy renders, model weights, stealth profiles or fast-anything replays."""
    if not (COMMIT.search(command) or ADD.search(command)):
        return None
    root = repository_root(cwd)
    if root is None:
        return None
    paths = committed_paths(root, command) or set()
    lfs = _lfs_tracked_suffixes(root)
    blocked = []
    for rel in sorted(paths):
        low = rel.replace("\\", "/").lower()
        if any(part in f"/{low}/" or low.startswith(part) for part in HEAVY_ARTIFACT_PARTS):
            blocked.append(rel)
            continue
        if RENDER_FRAME_PNG.search(low):
            blocked.append(rel)
            continue
        for ext in HEAVY_BINARY_EXTS:
            if low.endswith(ext) and ext not in lfs:
                blocked.append(rel)
                break
    if not blocked:
        return None
    return ("Git binary hygiene blocked heavy artifacts, profiles or replay recordings from being staged/committed: "
            + ", ".join(blocked[:8]))


def sdd_write_guard(cwd: Path, file_path: Path) -> str | None:
    """Prevent direct source-code edits when .specify/.phase indicates specify or plan stage."""
    root = repository_root(cwd)
    if root is None:
        return None
    phase_file = root / ".specify" / ".phase"
    if not phase_file.is_file():
        return None
    phase = phase_file.read_text(encoding="utf-8", errors="ignore").strip().lower()
    if phase not in ("specify", "plan"):
        return None
    norm = str(file_path).replace("\\", "/").lower()
    if norm.endswith(CODE_WRITE_SUFFIXES) or any(seg in norm for seg in ("/src/", "/scripts/", "/app/")):
        return f"SDD layer isolation: cannot edit source code ({file_path.name}) while .specify/.phase is '{phase}'."
    return None


def find_standard_script() -> Path | None:
    override = os.environ.get("STANDARD_PY")
    candidates = [Path(override)] if override else []
    root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if root:
        candidates.append(Path(root) / "skills" / "repo-setup" / "standard" / "scripts" / "standard.py")
    return next((path for path in candidates if path.is_file()), None)


def repository_root(start: Path) -> Path | None:
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def git_lines(root: Path, *args: str) -> list[str]:
    try:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [line.strip() for line in out.stdout.splitlines() if line.strip()]


ADD = re.compile(r"\bgit\s+add\s+([^;&|\n]*)")


def committed_paths(root: Path, command: str) -> set[str] | None:
    """The files this commit will hold: what is staged, what `git add` in the same command adds, and the tracked
    changes of `commit -a`. None when it cannot be told, so every error of the check counts."""
    paths = set(git_lines(root, "diff", "--cached", "--name-only"))
    for match in ADD.finditer(command):
        try:
            words = [w for w in shlex.split(match.group(1)) if not w.startswith("-") or w in ("-A", "--all")]
        except ValueError:
            return None
        if any(w in (".", "-A", "--all", "*") for w in words) or not words:
            paths |= set(git_lines(root, "diff", "--name-only")) | set(git_lines(root, "ls-files", "--others", "--exclude-standard"))
        else:
            paths |= {w.replace("\\", "/").removeprefix("./") for w in words}
    if re.search(r"\bgit\s+commit\b[^\n]*\s(-[a-zA-Z]*a[a-zA-Z]*|--all)\b", command):
        paths |= set(git_lines(root, "diff", "--name-only"))
    return paths or None


def about(where: str, paths: set[str]) -> bool:
    """Whether an error of the check names one of the committed files or a folder that holds one."""
    target = where.split(":", 1)[0].strip().rstrip("/")
    return any(path == target or path.startswith(target + "/") for path in paths)


def commit_gate(cwd: Path, command: str = "") -> str | None:
    """Return the reason to block a commit, or None to let it through. Only errors about the files this commit holds
    block it: a file the owner added meanwhile, outside the commit, is theirs to fix."""
    root = repository_root(cwd)
    script = find_standard_script()
    if root is None or script is None or not (root / ".standard.yml").exists():
        return None
    try:
        # The plain format: inside GitHub Actions the check prints annotations, which carry no "ERROR" prefix.
        env = {key: value for key, value in os.environ.items() if key != "GITHUB_ACTIONS"}
        result = subprocess.run([sys.executable, str(script), "check", str(root)], capture_output=True,
                                text=True, timeout=90, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode == 0:
        return None
    if "PyYAML is required" in (result.stdout + result.stderr):
        return None
    errors = [line for line in result.stdout.splitlines() if line.startswith("ERROR")]
    paths = committed_paths(root, command)
    # A failed check whose errors cannot be read blocks the commit: the gate fails closed.
    if paths is not None and errors:
        errors = [line for line in errors if about(line[len("ERROR"):].strip(), paths)]
        if not errors:
            return None
    return ("The standard check fails on files of this commit, so it is blocked. Fix these first:\n" + "\n".join(errors[:10]))


# A delegate/<run id> branch is scratch the standard made for one delegation, with the run's record in
# ~/.standards/runs. Deleting it is cleanup, not the loss of the owner's work, so it does not need the owner.
OWNED_BRANCH = re.compile(r"\bgit\s+branch\s+-D\s+delegate/(\d{8}-\d{6}-[0-9a-f]{6})(?=\s*(?:$|[;&|>\n]))")


def without_owned_deletions(command: str) -> str:
    runs = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards") / "runs"
    return OWNED_BRANCH.sub(lambda m: "" if (runs / f"{m.group(1)}.json").is_file() else m.group(0), command)


# A recursive deletion inside a temporary folder (the session's scratchpad, the system temp folder, a delegation's
# worktree) removes nothing of the owner's. Variables set earlier in the same command are resolved, and anything
# not resolved, a glob, a ".." or a path outside those folders still asks.
RM_RF = re.compile(r"\brm\s+-[a-z]*(?:r[a-z]*f|f[a-z]*r)[a-z]*\s+([^;&|\n<>]+)", re.IGNORECASE)
ASSIGN = re.compile(r"""(?:^|[;&|\s])([A-Za-z_]\w*)=(?:"([^"$`]*)"|'([^']*)'|([^\s;&|"'$`]+))""")


def plain_path(text: str) -> str:
    """One spelling for C:\\x, C:/x and /c/x, compared without case."""
    text = text.replace("\\", "/").rstrip("/")
    drive = re.match(r"^/([a-zA-Z])(/|$)", text)
    if drive:
        text = f"{drive.group(1)}:{text[2:]}"
    return text.lower()


def scratch_roots() -> list[str]:
    import tempfile
    standards = Path(os.environ.get("STANDARDS_HOME") or Path.home() / ".standards")
    roots = [tempfile.gettempdir(), "/tmp", str(standards / "worktrees"),
             *(os.environ[name] for name in ("TMPDIR", "TEMP", "TMP") if os.environ.get(name))]
    return [plain_path(root) for root in roots if root]


def is_scratch(target: str, roots: list[str]) -> bool:
    if not target or any(mark in target for mark in ("$", "*", "?", "[", "~", "`")) or ".." in target.replace("\\", "/").split("/"):
        return False
    path = plain_path(target)
    return any(path.startswith(root + "/") for root in roots)


def without_scratch_deletions(command: str) -> str:
    values = {m.group(1): next(g for g in m.groups()[1:] if g is not None) for m in ASSIGN.finditer(command)}
    values.update({k: v for k, v in os.environ.items() if k in ("TMPDIR", "TEMP", "TMP") and k not in values})
    roots = scratch_roots()

    def resolve(text: str) -> str:
        return re.sub(r"\$\{?([A-Za-z_]\w*)\}?", lambda m: values.get(m.group(1), m.group(0)), text)

    def drop(match: re.Match) -> str:
        text = match.group(1)
        if match.end() < len(command) and command[match.end()] == ">":
            text = re.sub(r"\s\d$", "", text)  # the 2 of 2>/dev/null
        try:
            targets = shlex.split(resolve(text))
        except ValueError:
            return match.group(0)
        targets = [t for t in targets if not t.startswith("-")]
        return "" if targets and all(is_scratch(t, roots) for t in targets) else match.group(0)
    return RM_RF.sub(drop, command)


PS_DELETION = re.compile(PS_REMOVE + r"\s+([^;&|\n<>]+)", re.IGNORECASE)
PS_SAFE_FLAG = re.compile(r"-(?:r(?:ecurse)?|fo(?:rce)?|path|literalpath|confirm:\$false)", re.IGNORECASE)
PS_TEMP = re.compile(r"\$env:(TEMP|TMP)\b", re.IGNORECASE)


def without_powershell_scratch_deletions(command: str) -> str:
    """The same exception for Remove-Item. A flag or a target that is not understood still asks."""
    if re.search(r"\$env:(TEMP|TMP)\s*=", command, re.IGNORECASE):
        return command
    roots = [root for root in scratch_roots() if root != "/tmp"]  # PowerShell reads /tmp as a folder of the drive

    def drop(match: re.Match) -> str:
        text = PS_TEMP.sub(lambda m: os.environ.get(m.group(1).upper(), m.group(0)), match.group(1))
        words = [a or b or c for a, b, c in re.findall(r"\"([^\"]*)\"|'([^']*)'|([^\s,\"']+)", text)]
        targets = [w for w in words if not w.startswith("-")]
        flags = [w for w in words if w.startswith("-")]
        safe = targets and all(PS_SAFE_FLAG.fullmatch(f) for f in flags) and all(is_scratch(t, roots) for t in targets)
        return "" if safe else match.group(0)
    return PS_DELETION.sub(drop, command)


def merge_script() -> Path | None:
    """merge_when_green.py from the standards checkout or from the copy the plugin ships."""
    candidates = [Path(__file__).resolve().parents[1] / "scripts"]
    if os.environ.get("CLAUDE_PLUGIN_ROOT"):
        candidates.append(Path(os.environ["CLAUDE_PLUGIN_ROOT"]) / "skills" / "repo-setup" / "standard" / "scripts")
    return next((c / "merge_when_green.py" for c in candidates if (c / "merge_when_green.py").is_file()), None)


def merge_decision(command: str) -> dict:
    """A direct merge asks the owner. With the owner's setting when-green it goes through the checked merge instead."""
    script = merge_script()
    setting = "ask"
    if script is not None:
        sys.path.insert(0, str(script.parent))
        try:
            import merge_when_green
            setting = merge_when_green.owner_setting()
        except Exception:  # noqa: BLE001 (a broken tool keeps the merge with the owner)
            setting = "ask"
    if setting == "when-green" and not re.search(r"--admin\b", command):
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": (
                                           "The owner allows merges once every check passed. Merge with "
                                           f'python "{script}" <PR> --wait 1800, which checks that first and never bypasses the rules.')}}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                   "permissionDecisionReason": "This is merging a pull request. The owner decides."}}


def decide(data: dict) -> dict | None:
    command = (data.get("tool_input") or {}).get("command") or ""
    stealth_reason = stealth_local_block(command)
    if stealth_reason:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": stealth_reason}}
    if MERGE.search(command):
        return merge_decision(command)
    checked = without_scratch_deletions(without_owned_deletions(command))
    rules = ASK
    if data.get("tool_name") == "PowerShell":
        checked = without_powershell_scratch_deletions(checked)
        rules = ASK + POWERSHELL_ASK
    for pattern, what in rules:
        if re.search(pattern, checked, re.IGNORECASE):
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                           "permissionDecisionReason": f"This is {what}. The owner decides."}}
    cwd = Path(data.get("cwd") or os.getcwd())
    heavy_reason = heavy_artifact_gate(cwd, command)
    if heavy_reason:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": heavy_reason}}
    if COMMIT.search(command):
        reason = commit_gate(cwd, command)
        if reason:
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": reason}}
    return None


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):  # UTF-8 from Claude Code. A Windows pipe reads cp1252 and PowerShell adds a BOM
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    decision = decide(data)
    if decision:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
