#!/usr/bin/env python3
"""Manage the local Colibri server: status, ensure, start, stop, models and a measured test request.

Colibri is a local inference engine with an OpenAI-compatible API. It runs from a clone under
~/.standards/tools/colibri (executors.colibri.home in settings/orchestration.yml). Nothing here
installs or downloads: that is `coli setup`, run by scripts/standards.ps1.
With auto_start a delegation starts a stopped server, and `idle-stop` stops it after idle_stop_min without use.
Only a server started that way is stopped automatically. A stopped server is never replaced by another model.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import orchestrate  # noqa: E402


def settings() -> dict:
    conf = orchestrate.policy()["executors"]["colibri"]
    return {**conf, "home": Path(str(conf["home"]).replace("~", str(Path.home()), 1))}


def coli(*args: str, timeout: int = 60) -> dict:
    script = settings()["home"] / "c" / "coli"
    return orchestrate.run([sys.executable, str(script), *args], timeout=timeout)


def server_status() -> dict:
    """The `coli status --json` fields, or an error. The server block says state, urls and the model id."""
    result = coli("status", "--json", timeout=30)
    try:
        return json.loads(result["stdout"])
    except ValueError:
        return {"error": (result["stderr"] or result["stdout"])[-300:] or "coli status gave no JSON"}


def probe(conf: dict | None = None) -> dict:
    """What the API itself answers. It is the proof that the server is up, whatever the launcher says."""
    return orchestrate.detect_colibri(conf or settings())


def stop() -> dict:
    return coli("stop", timeout=60)


def start() -> dict:
    return coli("start", "--background", "--no-browser", timeout=60)


def ensure(timeout_s: int | None = None, restarts: int = 1, conf: dict | None = None) -> dict:
    """Make the server answer. It starts a stopped server and restarts a broken one at most `restarts` times."""
    conf = conf or settings()
    limit = timeout_s or conf.get("ready_timeout_s", 300)
    for attempt in range(restarts + 1):
        info = probe(conf)
        if info["up"] and info["models"]:
            return {"ok": True, "attempts": attempt, **info}
        if attempt:
            stop()
        started = start()
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            info = probe(conf)
            if info["up"] and info["models"]:
                return {"ok": True, "attempts": attempt + 1, **info}
            state = (server_status().get("server") or {}).get("state")
            if state in {"error", "stopped"}:
                break
            time.sleep(5)
    log = coli("logs", "-n", "20", timeout=30)
    return {"ok": False, "error": "Colibri did not answer", "start_exit": started["exit"],
            "log_tail": (log["stdout"] or log["stderr"])[-1500:], **info}


# On demand start and idle stop. State and locks live under STANDARDS_HOME.
# The state file holds `owned` (the server this mechanism started), `uses` (running delegations) and `last_use`.

POLL_S = 30
STATE_LOCK_STALE_S = 180
WATCHER_STALE_S = 300


def alive(pid) -> bool:
    import supervisor
    return supervisor.alive(pid)


def state_path() -> Path:
    return orchestrate.home() / "colibri-state.json"


def watcher_lock() -> Path:
    return orchestrate.home() / "colibri-idle.lock"


def lock_holder(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def lock_is_stale(path: Path, stale_s: float) -> bool:
    try:
        age = time.time() - path.stat().st_mtime
    except OSError:
        return False
    pid = lock_holder(path)
    return age > stale_s or (pid is not None and pid != os.getpid() and not alive(pid))


def acquire(path: Path, stale_s: float) -> bool:
    """One try at a lock file. A lock of a dead process, or older than `stale_s`, is taken over."""
    for _ in range(2):
        try:
            handle = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            if not lock_is_stale(path, stale_s):
                return False
            path.unlink(missing_ok=True)
            continue
        os.write(handle, str(os.getpid()).encode("ascii"))
        os.close(handle)
        return True
    return False


@contextlib.contextmanager
def locked(name: str, stale_s: float):
    path = orchestrate.home() / name
    while not acquire(path, stale_s):
        time.sleep(0.2)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


@contextlib.contextmanager
def state():
    """The state, read and written back under its lock."""
    with locked("colibri-state.lock", STATE_LOCK_STALE_S):
        try:
            data = json.loads(state_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        yield data
        orchestrate.write_json(state_path(), data)


def spawn_watcher() -> None:
    """A detached `colibri.py idle-stop`, with no console window, that outlives this process."""
    if os.name == "nt":
        flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
    else:
        flags = {"start_new_session": True}
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "idle-stop"], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)


def watch_if_owned() -> None:
    with state() as data:
        path = watcher_lock()
        if data.get("owned") and (not path.exists() or lock_is_stale(path, WATCHER_STALE_S)):
            spawn_watcher()


@contextlib.contextmanager
def in_use():
    """Mark one delegation, so the server is not stopped under it. Last use is refreshed at start and end."""
    token = uuid.uuid4().hex
    with state() as data:
        data["last_use"] = time.time()
        data.setdefault("uses", {})[token] = {"pid": os.getpid(), "at": time.time()}
    try:
        yield
    finally:
        with state() as data:
            data["last_use"] = time.time()
            data.get("uses", {}).pop(token, None)
        watch_if_owned()


def forget_owned() -> None:
    """The owner started or stopped the server by hand: it is not this mechanism's to stop any more."""
    if state_path().exists():
        with state() as data:
            data.pop("owned", None)


def server_block() -> dict:
    return server_status().get("server") or {}


def autostart(conf: dict) -> tuple[dict, str | None]:
    """(API info, why it could not start). Two delegations at once start the server once."""
    ready_s = conf.get("ready_timeout_s", 300)
    with locked("colibri-start.lock", 2 * ready_s + 300):
        info = probe(conf)
        if info["up"] and info["models"]:
            return info, None
        before = server_block().get("state")
        if before not in ("stopped", "loading", "ready"):
            return info, "`coli status` did not say whether the server is stopped, so it was not started"
        ours = before == "stopped"
        if ours:
            need = conf.get("min_free_ram_gb", 0)
            free = orchestrate.free_memory_bytes()
            if need and free is None:
                return info, f"free RAM cannot be read and the start needs {need} GB"
            if need and free < need * 1024 ** 3:
                return info, f"{free / 1024 ** 3:.1f} GB of RAM are free and the start needs {need} GB"
            with state() as data:
                data["owned"] = {"pid": None, "started": orchestrate.now()}
                data["last_use"] = time.time()
            watch_if_owned()
        # A server someone else started is never restarted: a restart stops it first.
        result = ensure(restarts=1 if ours else 0, conf=conf)
        if ours:
            pid = server_block().get("pid")
            with state() as data:
                if data.get("owned"):
                    data["owned"]["pid"] = pid
        if not result.get("ok"):
            return {**info, "up": False}, result.get("error", "Colibri did not answer")
        return result, None


def idle_check(conf: dict, data: dict) -> float | None:
    """One look of the watcher: seconds to wait before the next one, or None when nothing is left to stop."""
    owned = data.get("owned")
    if not owned:
        return None
    limits = orchestrate.policy().get("limits") or {}
    # Longer than any delegation: an older mark belongs to a process that died and left its pid to another one.
    longest = (limits.get("opencode_timeout_s", 600) + limits.get("test_timeout_s", 600)
               + 2 * conf.get("ready_timeout_s", 300) + 3600)
    data["uses"] = {token: use for token, use in data.get("uses", {}).items()
                    if time.time() - use["at"] < longest and alive(use["pid"])}
    if data["uses"]:
        return POLL_S
    left = data.get("last_use", 0) + conf.get("idle_stop_min", 15) * 60 - time.time()
    if left > 0:
        return min(left, POLL_S)
    block = server_block()
    if not block.get("state"):
        return POLL_S
    # Another process id is a server started by someone else after ours ended.
    theirs = owned.get("pid") and block.get("pid") and owned["pid"] != block["pid"]
    if block["state"] != "stopped" and not theirs and stop().get("exit") != 0:
        return POLL_S
    data.pop("owned", None)
    return None


def idle_stop() -> dict:
    """Stop the server this mechanism started once it has been idle, then exit. Only one watcher runs."""
    path = watcher_lock()
    if not acquire(path, WATCHER_STALE_S):
        return {"ok": True, "note": "another idle watcher is running"}
    while True:
        with state() as data:
            wait = idle_check(settings(), data)
            if wait is None:
                # Released under the state lock, so a delegation that claims a server next starts a new watcher.
                path.unlink(missing_ok=True)
                return {"ok": True, "note": "nothing left to stop"}
        os.utime(path)
        time.sleep(wait)


def chat(prompt: str, max_tokens: int = 64) -> dict:
    """One real request. Tokens and latency come from the server's own usage block and are appended to telemetry."""
    conf = settings()
    info = probe(conf)
    if not info["up"]:
        return {"ok": False, "error": "Colibri is not running"}
    model = info["models"][0]
    began = time.monotonic()
    try:
        reply = orchestrate.http_json(f"{conf['url'].rstrip('/')}/v1/chat/completions",
                                      {"model": model, "messages": [{"role": "user", "content": prompt}],
                                       "max_tokens": max_tokens}, timeout=conf.get("chat_timeout_s", 600))
    except (OSError, ValueError, urllib.error.URLError) as error:
        return {"ok": False, "model": model, "error": str(error)[:300]}
    seconds = round(time.monotonic() - began, 2)
    usage = reply.get("usage") or {}
    out = usage.get("completion_tokens")
    row = {"date": orchestrate.now(), "provider": "colibri", "model": model, "seconds": seconds,
           "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": out,
           "tokens_per_second": round(out / seconds, 2) if out and seconds else None}
    orchestrate.append_telemetry(row)
    text = ((reply.get("choices") or [{}])[0].get("message") or {}).get("content")
    return {"ok": bool(text), "reply": (text or "")[:300], **row}


# The MCP server of Colibri can install a model of tens of gigabytes and stop the server a task is using.
# An agent may read the state, never change it. The orchestrator starts and stops Colibri itself.
DENIED_MCP_TOOLS = ("colibri_install", "colibri_start", "colibri_stop")


def apply_mcp(data: dict, conf: dict) -> dict:
    """Add Colibri's own MCP server to an OpenCode config and deny its tools that change the machine. Other keys stay."""
    coli = Path(str(conf["home"])) / "c" / "coli"
    data.setdefault("mcp", {})["colibri"] = {"type": "local", "command": [sys.executable, str(coli), "mcp"],
                                             "enabled": True, "timeout": 20000}
    tools = data.setdefault("tools", {})
    for name in DENIED_MCP_TOOLS:
        tools[name] = False
    return data


def register(target: Path | None = None) -> dict:
    """Add Colibri as an OpenCode provider and MCP server in the global config, after a backup. Other keys stay as they are."""
    conf = settings()
    info = probe(conf)
    if not info["up"] or not info["models"]:
        return {"ok": False, "error": "Colibri is not running, so its model id is unknown (python scripts/colibri.py ensure)"}
    path = (target or Path.home() / ".config" / "opencode") / "opencode.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"$schema": "https://opencode.ai/config.json"}
    if path.exists():
        backup = path.with_name(f"opencode.json.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    block = {"npm": "@ai-sdk/openai-compatible", "name": "Colibri (local)",
             "options": {"baseURL": f"{conf['url'].rstrip('/')}/v1"},
             "models": {name: {"name": f"{name} (Colibri)"} for name in info["models"]}}
    data.setdefault("provider", {})["colibri"] = block
    apply_mcp(data, conf)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "config": str(path), "models": info["models"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "start", "stop", "models", "register", "idle-stop"):
        sub.add_parser(name)
    p = sub.add_parser("ensure")
    p.add_argument("--timeout", type=int)
    p = sub.add_parser("chat")
    p.add_argument("--prompt", default="Reply with the single word: ready")
    args = parser.parse_args(argv)
    if args.command == "status":
        result = {"api": probe(), "launcher": server_status()}
    elif args.command == "models":
        result = probe()
    elif args.command == "ensure":
        result = ensure(args.timeout)
        if result.get("attempts"):
            forget_owned()
    elif args.command == "idle-stop":
        result = idle_stop()
    elif args.command == "register":
        result = register()
    elif args.command == "chat":
        result = chat(args.prompt)
    else:
        forget_owned()
        result = (start if args.command == "start" else stop)()
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok", result.get("up", result.get("exit", 0) == 0)) else 1


if __name__ == "__main__":
    import console
    console.safe_output()
    raise SystemExit(main())
