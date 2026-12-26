"""The hook that makes the fitting skill and tester agent run without the owner naming them.
Run: python -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hooks"))
import skill_gate  # noqa: E402

WEB = {"intent": "work", "recipe": "web-experience"}


class SkillGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        (self.repo / ".git").mkdir(parents=True)
        env = mock.patch.dict(os.environ, {"STANDARDS_HOME": str(Path(tmp.name) / "home")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("STANDARDS_SKILL_GATE", None)

    def prompt(self, text, decision=None):
        return skill_gate.on_prompt({"session_id": "s", "prompt": text}, decision)

    def event(self, name, tool=None, **more):
        tool_input = {k: more.pop(k) for k in ("file_path", "skill", "subagent_type") if k in more}
        return skill_gate.decide({"session_id": "s", "hook_event_name": name, "tool_name": tool, "tool_input": tool_input,
                                  "cwd": str(self.repo), **more})

    def test_the_skill_comes_from_the_recipe_or_from_narrow_words(self):
        for text, decision, skill in (
                ("Mejora el diseño", WEB, "web-improve"), ("Crea una web", {"intent": "work", "recipe": "web-create"}, "web-improve"),
                ("Haz una app", {"intent": "work", "recipe": "desktop-create"}, "desktop-improve"), ("Corrige la ventana", {"intent": "work", "recipe": "windows-app"}, "desktop-improve"),
                ("Corrige el cálculo", {"intent": "work", "recipe": "windows-app"}, None), ("Corrige el bug", {"intent": "work", "recipe": "general-code"}, None),
                ("Mejora este repo", {"intent": "work", "recipe": "general-code"}, "repo-improve"), ("modo profesor, qué es BigQuery", None, "gcp-tutor"),
                ("¿Qué cambiarías?", None, None)):
            with self.subTest(text):
                self.assertEqual(skill_gate.pick(text, decision), skill)

    def test_every_named_skill_and_agent_exists(self):
        for name in {*skill_gate.RECIPE_SKILLS.values(), *(s for s, _ in skill_gate.WORD_SKILLS), "desktop-improve"}:
            self.assertTrue((ROOT / "skills" / name / "SKILL.md").is_file(), name)
        for agent, _ in skill_gate.TESTERS.values():
            self.assertTrue((ROOT / "agents" / f"{agent}.md").is_file(), agent)

    def test_the_first_edit_waits_for_the_skill_and_a_retry_passes(self):
        self.assertIn("standards:web-improve", self.prompt("Mejora el diseño", WEB))
        self.assertIsNone(self.event("PreToolUse", "Edit", file_path="C:/elsewhere/a.css" if os.name == "nt" else "/elsewhere/a.css"))
        self.assertIsNone(self.event("PreToolUse", "Edit", file_path="a.css", agent_id="sub"))
        self.assertEqual(self.event("PreToolUse", "Edit", file_path="a.css")["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIsNone(self.event("PreToolUse", "Edit", file_path="a.css"))

    def test_a_loaded_skill_is_not_asked_again_and_a_follow_up_keeps_the_request(self):
        self.prompt("Mejora el diseño", WEB)
        self.prompt("sí")
        self.event("PostToolUse", "Skill", skill="standards:web-improve")
        self.assertIsNone(self.event("PreToolUse", "Edit", file_path="a.css"))
        self.assertIsNone(self.prompt("Mejora los colores", WEB))

    def test_the_end_asks_once_for_the_tester(self):
        self.event("PostToolUse", "Edit", file_path="page.html")
        self.assertIsNone(self.event("Stop", background_tasks=[{"id": "1"}]))
        self.assertIn("standards:web-tester", self.event("Stop")["reason"])
        self.assertIsNone(self.event("Stop"))

    def test_the_end_passes_with_the_tester_or_without_a_page(self):
        self.event("PostToolUse", "Edit", file_path="notes.md")
        self.assertIsNone(self.event("Stop"))
        self.event("PostToolUse", "Edit", file_path="page.html")
        self.event("PostToolUse", "Agent", subagent_type="standards:web-tester")
        self.assertIsNone(self.event("Stop"))

    def test_a_window_is_seen_in_the_code(self):
        (self.repo / "app.py").write_text("import tkinter as tk\n", encoding="utf-8")
        self.event("PostToolUse", "Write", file_path="app.py")
        self.assertIn("standards:desktop-tester", self.event("Stop")["reason"])

    def test_off_and_bad_input_do_nothing(self):
        self.prompt("Mejora el diseño", WEB)
        with mock.patch.dict(os.environ, {"STANDARDS_SKILL_GATE": "0"}):
            self.assertIsNone(self.event("PreToolUse", "Edit", file_path="a.css"))
        for text in ("not json", "[]", "{}"):
            ran = subprocess.run([sys.executable, str(ROOT / "hooks" / "skill_gate.py")], input=text, capture_output=True, text=True, timeout=30)
            self.assertEqual((ran.returncode, ran.stdout), (0, ""))

    def test_hooks_json_runs_it_on_its_three_events(self):
        config = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        for event in ("PreToolUse", "PostToolUse", "Stop"):
            self.assertTrue(any("skill_gate.py" in h["command"] for g in config[event] for h in g["hooks"]), event)


if __name__ == "__main__":
    unittest.main()
