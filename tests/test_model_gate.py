"""Tests for automatic model tier enforcement (hooks/model_gate.py) in Claude Code and Antigravity."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "hooks"))

import antigravity_hook  # noqa: E402
import learn_capture  # noqa: E402
import learnings  # noqa: E402
import model_gate  # noqa: E402
import session_probe  # noqa: E402


def _git_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    (path / ".standard.yml").write_text("profile: docs\n", encoding="utf-8")
    (path / "notes.md").write_text("# Notes\n", encoding="utf-8")
    return path


class ModelGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_home = os.environ.get("STANDARDS_HOME")
        self.old_gate = os.environ.get("STANDARDS_MODEL_GATE")
        self.old_sup = os.environ.get("STANDARDS_NO_SUPERVISOR")
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        os.environ.pop("STANDARDS_MODEL_GATE", None)
        os.environ["STANDARDS_NO_SUPERVISOR"] = "1"
        self.repo = _git_repo(self.root / "gcp_pdc_fieldnotes")

    def tearDown(self):
        for key, val in (
            ("STANDARDS_HOME", self.old_home),
            ("STANDARDS_MODEL_GATE", self.old_gate),
            ("STANDARDS_NO_SUPERVISOR", self.old_sup),
        ):
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

    def test_claude_gives_a_generic_subagent_a_cheaper_model(self):
        for name, prompt, model in (("general-purpose", "Read and investigate module 08", "haiku"),
                                    ("general-purpose", "Write the new page", "sonnet"), ("web-fetch", "Summarize the page", "haiku")):
            with self.subTest(prompt):
                call = {"subagent_type": name, "prompt": prompt, "description": "x"}
                out = model_gate.decide_claude({"tool_name": "Agent", "tool_input": call, "cwd": str(self.repo), "session_id": "s"})
                self.assertEqual(out["hookSpecificOutput"]["updatedInput"], {**call, "model": model})
                self.assertNotIn("permissionDecision", out["hookSpecificOutput"])

    def test_claude_blocks_generic_subagent_on_opus_and_records_learning(self):
        payload = {
            "tool_name": "Agent",
            "tool_input": {
                "subagent_type": "general-purpose",
                "model": "opus",
                "description": "Investigate modules 08 and 09",
                "prompt": "Read and investigate module 08 and module 09 files.",
            },
            "cwd": str(self.repo),
            "session_id": "s-claude-1",
        }
        decision = model_gate.decide_claude(payload)
        self.assertIsNotNone(decision)
        out = decision["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("repo-scout", out["permissionDecisionReason"])
        self.assertIn("haiku", out["permissionDecisionReason"])

        rows = learnings.list_learnings(category="model-routing")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["repo"], "gcp_pdc_fieldnotes")
        self.assertEqual(rows[0]["client"], "claude")

    def test_claude_allows_tiered_agents_and_explicit_cheaper_models(self):
        allowed_cases = [
            {"subagent_type": "repo-scout", "prompt": "Find module 08"},
            {"subagent_type": "delegate-runner", "prompt": "Run opencode"},
            {"subagent_type": "item-worker", "prompt": "Apply item 1"},
            {"subagent_type": "standards:item-worker", "prompt": "Apply item 1"},
            {"subagent_type": "deep-reviewer", "prompt": "Audit architecture"},
            {"subagent_type": "general-purpose", "model": "sonnet", "prompt": "Check modules"},
            {"subagent_type": "Explore", "model": "haiku", "prompt": "Search"},
        ]
        for tool_input in allowed_cases:
            with self.subTest(tool_input=tool_input):
                decision = model_gate.decide_claude({
                    "tool_name": "Agent",
                    "tool_input": tool_input,
                    "cwd": str(self.repo),
                    "session_id": "s-claude-2",
                })
                self.assertIsNone(decision)

        # Overriding a cheaper agent to opus is still denied.
        bad = model_gate.decide_claude({
            "tool_name": "Agent",
            "tool_input": {"subagent_type": "repo-scout", "model": "opus", "prompt": "Find X"},
            "cwd": str(self.repo),
            "session_id": "s-claude-2",
        })
        self.assertIsNotNone(bad)
        self.assertEqual(bad["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_antigravity_subagent_gate_blocks_inherit_and_allows_flash_and_named_agents(self):
        denied = antigravity_hook.handle_pre_tool({
            "cwd": str(self.repo),
            "conversationId": "ag-1",
            "toolCall": {
                "name": "invoke_subagent",
                "args": {"TypeName": "self", "Role": "Module Investigator", "Prompt": "Investigate module 08"},
            },
        })
        self.assertEqual(denied["decision"], "deny")
        self.assertIn("repo-scout", denied["reason"])

        denied_research = antigravity_hook.handle_pre_tool({
            "cwd": str(self.repo),
            "conversationId": "ag-1",
            "toolCall": {
                "name": "invoke_subagent",
                "args": {"TypeName": "research", "Model": "inherit", "Role": "Scout", "Prompt": "Read docs"},
            },
        })
        self.assertEqual(denied_research["decision"], "deny")

        for args in (
            {"TypeName": "repo-scout", "Role": "Scout", "Prompt": "Find X"},
            {"TypeName": "delegate-runner", "Role": "Delegator", "Prompt": "Run opencode"},
            {"TypeName": "item-worker", "Role": "Worker", "Prompt": "Edit template"},
            {"TypeName": "deep-reviewer", "Role": "Reviewer", "Prompt": "Review PR"},
            {"TypeName": "research", "Model": "flash", "Role": "Scout", "Prompt": "Read docs"},
        ):
            with self.subTest(args=args):
                res = antigravity_hook.handle_pre_tool({
                    "cwd": str(self.repo),
                    "conversationId": "ag-1",
                    "toolCall": {"name": "invoke_subagent", "args": args},
                })
                self.assertEqual(res["decision"], "allow")

    def test_direct_edit_gate_nudges_once_then_allows_retry_and_respects_delegation(self):
        fake_route = {"executor": "opencode", "model": "opencode/deepseek-flash-free", "reasons": ["free"]}
        with mock.patch.object(model_gate, "live_capabilities", return_value={"opencode": {"path": "/usr/bin/opencode"}}), \
             mock.patch("orchestrate.route", return_value=fake_route):
            first = model_gate.check_direct_edit(
                str(self.repo / "notes.md"), cwd=self.repo, session="sess-edit-1", client="claude"
            )
            self.assertIsNotNone(first)
            self.assertIn("docs-small", first)
            self.assertIn("opencode/deepseek-flash-free", first)
            self.assertIn("delegate opencode", first)

            # Retry goes through cleanly so it never deadlocks.
            second = model_gate.check_direct_edit(
                str(self.repo / "notes.md"), cwd=self.repo, session="sess-edit-1", client="claude"
            )
            self.assertIsNone(second)

            # Protected files and subagents are never nudged.
            self.assertIsNone(
                model_gate.check_direct_edit(str(self.repo / "AGENTS.md"), cwd=self.repo, session="sess-edit-2", client="claude")
            )
            self.assertIsNone(
                model_gate.check_direct_edit(
                    str(self.repo / "notes.md"), cwd=self.repo, session="sess-edit-3", client="claude", is_subagent=True
                )
            )

            # Once orchestrate.py delegate ran in this session, direct edits are allowed without nudging.
            learn_capture.on_bash_post(
                'python scripts/orchestrate.py delegate opencode --repo . --model opencode/deepseek-flash-free --task "edit"',
                "verified",
                0,
                cwd=self.repo,
                session="sess-delegated",
                client="claude",
            )
            after = model_gate.check_direct_edit(
                str(self.repo / "notes.md"), cwd=self.repo, session="sess-delegated", client="claude"
            )
            self.assertIsNone(after)

    def test_direct_edit_gate_does_not_nudge_toward_an_executor_that_only_answers(self):
        fake_route = {"executor": "ollama", "model": "qwen3.5:4b", "reasons": ["local"]}
        with mock.patch.object(model_gate, "live_capabilities", return_value={"ollama": {"up": True}}), \
             mock.patch("orchestrate.route", return_value=fake_route):
            self.assertIsNone(
                model_gate.check_direct_edit(str(self.repo / "notes.md"), cwd=self.repo, session="sess-ollama", client="claude")
            )

    def test_live_capabilities_refreshes_ollama_when_it_wakes_up_mid_session(self):
        stale = {"opencode": {"path": "/usr/bin/opencode"}, "ollama": {"up": False, "models": []}}
        fresh_ollama = {"up": True, "models": [{"name": "qwen3.5:4b"}]}
        with mock.patch("orchestrate.cached_capabilities", return_value=stale), \
             mock.patch.object(model_gate, "ollama_answering", return_value=True), \
             mock.patch("orchestrate.detect_ollama", return_value=fresh_ollama):
            caps = model_gate.live_capabilities()
            self.assertTrue(caps["ollama"]["up"])
            self.assertEqual(caps["ollama"]["models"][0]["name"], "qwen3.5:4b")

    def test_session_probe_includes_live_model_routes(self):
        fake_summary = "Live model routes here: docs-small=opencode/free, classify=ollama/qwen3.5:4b, search/lint/test=tools."
        with mock.patch.object(session_probe, "recover"), \
             mock.patch.object(model_gate, "live_route_summary", return_value=fake_summary):
            text = session_probe.context(self.repo, client="claude") or ""
            self.assertIn("docs-small=opencode/free", text)
            self.assertIn("classify=ollama/qwen3.5:4b", text)

    def test_env_flag_disables_gate(self):
        os.environ["STANDARDS_MODEL_GATE"] = "0"
        decision = model_gate.decide_claude({
            "tool_name": "Agent",
            "tool_input": {"subagent_type": "general-purpose", "prompt": "Investigate"},
            "cwd": str(self.repo),
            "session_id": "s-off",
        })
        self.assertIsNone(decision)


if __name__ == "__main__":
    unittest.main()
