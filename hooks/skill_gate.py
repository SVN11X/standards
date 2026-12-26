#!/usr/bin/env python3
"""Make the skills and the tester agents of the standard run without the owner naming them.

A hook cannot start a skill or an agent, only add context, rewrite a tool call or block. So it works in three steps:

1. UserPromptSubmit (called by route_prompt.py): picks the skill that fits the request and names it.
2. PreToolUse on file writes: stops the first direct edit while that skill is not loaded. A retry goes through.
3. Stop: asks once for web-tester or desktop-tester when the session changed a page or a window without it.

Each request is stopped at most once per step, so a wrong pick costs one retry and never traps the session.
Subagents are left alone, because most of them have no Skill tool. STANDARDS_SKILL_GATE=0 turns it off.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))
import model_gate  # noqa: E402

RECIPE_SKILLS = {
    "repo-onboarding": "repo-setup", "pr-review": "code-review", "web-experience": "web-improve",
    "web-create": "web-improve", "desktop-create": "desktop-improve",
    "learning-site": "web-improve", "docs-academic": "docs-review", "web-motion-upgrade": "motion-create",
    "video-explainer": "motion-create", "repo-launch-video": "motion-create", "technical-explainer": "motion-create",
    "scene-3d-web": "motion-create", "scene-3d-blender": "motion-create", "media-asset-prep": "motion-create",
}
DESKTOP_RECIPES = {"windows-app", "learning-app"}
DESKTOP_WORDS = re.compile(r"\b(ventanas?|di[aá]logos?|bandeja|avisos?|formularios?|botones|bot[oó]n|window|dialog|tray|form|button)\b", re.IGNORECASE)
# Skills no recipe names. The words are narrow on purpose: a miss costs nothing, a wrong pick costs a retry.
WORD_SKILLS = (
    ("gcp-tutor", r"\bmodo profesor\b|\bprofesor de gcp\b|\b(repaso|simulacro) (de )?(gcp|pde)\b"),
    ("safe-patch", r"\bgit am\b|\.patch\b|\b(un|a|one) (parche|patch)\b"),
    ("tool-radar", r"\btool.radar\b|\b(eval[uú]a|evaluate)\b[^.\n]{0,40}\b(herramienta|librer[ií]a|plugin|tool|library)\b"),
    ("agent-benchmark", r"\bbenchmark\b[^.\n]{0,40}\b(modelos?|models?|agentes?|agents?)\b|\bcompara\w*\b[^.\n]{0,30}\bmodelos\b"),
    ("adversarial-testing", r"\badversarial\b|\bprompt injection\b|\bintenta romper\w*\b"),
    ("data-preservation", r"\b(p[eé]rdida de datos|data loss|sin perder (los )?datos)\b"),
    ("repo-improve", r"\b(mejora|improve|audita|audit|profesionaliza|moderniza)\w*\b[^.\n]{0,20}\b(repo|repositorio|repository|proyecto|project)\b"),
)
WEB_SUFFIXES = {".html", ".css", ".scss", ".tsx", ".jsx", ".vue", ".svelte", ".astro"}
WINDOW_CODE = re.compile(r"^\s*(?:import|from)\s+(?:tkinter|customtkinter|PyQt\d|PySide\d)\b", re.MULTILINE)
TESTERS = {"web": ("web-tester", "a page"), "desktop": ("desktop-tester", "a window")}


def off() -> bool:
    return os.environ.get("STANDARDS_SKILL_GATE") == "0"


def key(session: str) -> str:
    return f"{session}-skills"


def bare(name: object) -> str:
    """standards:web-improve and web-improve are the same skill. Another plugin's skill keeps its prefix."""
    return str(name or "").strip().removeprefix("/").removeprefix("standards:")


def pick(prompt: str, decision: dict | None) -> str | None:
    for skill, words in WORD_SKILLS:
        if re.search(words, prompt, re.IGNORECASE):
            return skill
    if not decision or decision.get("intent") not in ("work", "review", "setup"):
        return None
    recipe = decision.get("recipe")
    if recipe in DESKTOP_RECIPES and DESKTOP_WORDS.search(prompt):
        return "desktop-improve"
    return RECIPE_SKILLS.get(recipe)


def on_prompt(data: dict, decision: dict | None) -> str | None:
    """Name the skill of this request and remember it. A follow-up such as "yes" keeps the one before."""
    session, prompt = str(data.get("session_id") or ""), str(data.get("prompt") or "").strip()
    if off() or not session or not prompt:
        return None
    state = model_gate._read_state(key(session))
    loaded = state.get("loaded") or []
    if prompt.startswith("/"):
        model_gate._write_state(key(session), {**state, "loaded": sorted({*loaded, bare(prompt.split()[0])})})
        return None
    skill = pick(prompt, decision)
    if skill is None and not decision:
        return None
    model_gate._write_state(key(session), {"loaded": loaded, "skill": skill})
    if skill is None or skill in loaded:
        return None
    return (f"Skill for this request: `standards:{skill}`. Load it with the Skill tool before planning or editing, without "
            "asking. The first direct edit is stopped until it is loaded. If it does not fit the request, go on without it.")


def in_repository(raw: str, cwd: Path) -> Path | None:
    path = Path(raw)
    path = path if path.is_absolute() else cwd / path
    return path if raw and model_gate._repository_root(path) else None


def before_edit(data: dict, state: dict) -> dict | None:
    skill = state.get("skill")
    if data.get("agent_id") or not skill or skill in (state.get("loaded") or []) or state.get("edit_stopped"):
        return None
    tool_input = data.get("tool_input") or {}
    if in_repository(str(tool_input.get("file_path") or ""), Path(data.get("cwd") or os.getcwd())) is None:
        return None
    if not model_gate._write_state(key(str(data["session_id"])), {**state, "edit_stopped": True}):
        return None  # without a record of this stop, a retry would be stopped again
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": (
        f"Skill gate: this request fits `standards:{skill}` and it is not loaded. Load it with the Skill tool, then edit. "
        "If it does not fit, repeat the edit and it goes through.")}}


def edited_kind(path: Path) -> str | None:
    if path.suffix.lower() in WEB_SUFFIXES:
        return "web"
    if path.suffix.lower() == ".xaml":
        return "desktop"
    if path.suffix.lower() == ".py" and not path.name.startswith("test_"):
        try:
            return "desktop" if WINDOW_CODE.search(path.read_text(encoding="utf-8", errors="ignore")) else None
        except OSError:
            return None
    return None


def after_tool(data: dict, state: dict) -> None:
    tool, tool_input = data.get("tool_name"), data.get("tool_input") or {}
    if tool == "Skill":
        state["loaded"] = sorted({*(state.get("loaded") or []), bare(tool_input.get("skill"))})
    elif tool in ("Agent", "Task"):
        state["agents"] = sorted({*(state.get("agents") or []), bare(tool_input.get("subagent_type"))})
    else:
        path = in_repository(str(tool_input.get("file_path") or ""), Path(data.get("cwd") or os.getcwd()))
        kind = edited_kind(path) if path else None
        if kind is None or kind in (state.get("edited") or []):
            return
        state["edited"] = sorted({*(state.get("edited") or []), kind})
    model_gate._write_state(key(str(data["session_id"])), state)


def on_stop(data: dict, state: dict) -> dict | None:
    # Work still running in the background ends in another stop, which is the one to look at.
    if data.get("stop_hook_active") or data.get("background_tasks") or state.get("end_stopped"):
        return None
    missing = [TESTERS[kind] for kind in state.get("edited") or [] if TESTERS[kind][0] not in (state.get("agents") or [])]
    if not missing or not model_gate._write_state(key(str(data["session_id"])), {**state, "end_stopped": True}):
        return None
    return {"decision": "block", "reason": " ".join(
        f"This request changed {what} and `standards:{agent}` did not check it. Run that agent now, fix what it finds and "
        "report it. If nothing visible changed, say so and finish." for agent, what in missing)}


def decide(data: dict) -> dict | None:
    if off() or not data.get("session_id"):
        return None
    state = model_gate._read_state(key(str(data["session_id"])))
    event = data.get("hook_event_name")
    if event == "PreToolUse":
        return before_edit(data, state)
    if event == "PostToolUse":
        after_tool(data, state)
    if event == "Stop":
        return on_stop(data, state)
    return None


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):  # UTF-8 from Claude Code. A Windows pipe reads cp1252 and PowerShell adds a BOM
        sys.stdin.reconfigure(encoding="utf-8-sig")
    try:
        data = json.load(sys.stdin)
        decision = decide(data) if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001 (fail open, the session must go on)
        return 0
    if decision:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
