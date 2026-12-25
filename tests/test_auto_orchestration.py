"""Tests for automatic immediate parallel-agent and local-AI orchestration across Claude Code and Antigravity."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "hooks"))
sys.path.insert(0, str(ROOT / "tests"))

import orchestrate  # noqa: E402
import reinject  # noqa: E402
import router  # noqa: E402
import session_probe  # noqa: E402
import standard  # noqa: E402
import verify  # noqa: E402
from test_fingerprint import WEB, repo  # noqa: E402


class AutoOrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_home = os.environ.get("STANDARDS_HOME")
        self.old_sup = os.environ.get("STANDARDS_NO_SUPERVISOR")
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        os.environ["STANDARDS_NO_SUPERVISOR"] = "1"
        self.web = repo(self.root / "web", WEB)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("STANDARDS_HOME", None)
        else:
            os.environ["STANDARDS_HOME"] = self.old_home
        if self.old_sup is None:
            os.environ.pop("STANDARDS_NO_SUPERVISOR", None)
        else:
            os.environ["STANDARDS_NO_SUPERVISOR"] = self.old_sup

    def test_orchestration_policy_and_core_preferences_enable_auto_parallel_local_ai(self):
        conf = orchestrate.policy()
        routing = conf.get("routing") or {}
        self.assertIs(routing.get("auto_parallel"), True)
        self.assertIs(routing.get("auto_local_ai"), True)
        self.assertIs(routing.get("ask_before_orchestrate"), False)

        prefs = standard.core_preferences()
        self.assertLessEqual(len(prefs), 5)
        self.assertTrue(any("parallel agents and local AI" in p and "without asking" in p for p in prefs), prefs)

        rows = {r["id"]: r for r in verify.check_settings(ROOT)}
        self.assertEqual(rows["S.orchestration-policy"]["status"], "PASS", rows["S.orchestration-policy"])

    def test_session_probe_enforces_auto_orchestration_for_both_clients(self):
        sample = self.root / "sample"
        standard.init_repo(sample, {"profile": "software", "name": "sample", "setup_done": True, "description": "Sample."})
        standard.git_add_all(sample)
        for client in ("claude", "antigravity"):
            with self.subTest(client=client):
                text = session_probe.context(sample, client=client) or ""
                for expected in (
                    "Auto-orchestration (automatic, immediate, no asking)",
                    "without asking permission",
                    "route --all --repo .",
                    "parallel",
                    "delegate-runner",
                    "item-worker",
                    "review.py",
                ):
                    self.assertIn(expected, text)

    def test_router_render_enforces_immediate_parallel_local_ai_for_both_clients(self):
        open_session = {
            "owner": "session",
            "auto_parallel": True,
            "auto_local_ai": True,
            "ask_before_orchestrate": False,
            "task_ttl_h": 12,
            "max_context_chars": 2400,
            "local_only": False,
            "privacy": "personal-public",
            "cost_mode": "existing-subscription",
            "why_local": "",
        }
        claude_coord = router.render(
            router.decide("Corrige el botón", self.web, client="claude", limits={**open_session, "owner": "coordinator"}, session="c1"),
            2400,
        )
        self.assertIn("Execute immediately without asking", claude_coord)
        self.assertIn("plan_autopilot.py", claude_coord)
        self.assertIn("the session edits no file", claude_coord)
        self.assertNotIn("item-worker", claude_coord)

        claude_sess = router.render(
            router.decide("Corrige el botón", self.web, client="claude", limits=open_session, session="c2"),
            2400,
        )
        for expected in (
            "Auto-orchestrate immediately without asking",
            "orchestrate.py route --all --repo .",
            "orchestrate.py parallel",
            "item-worker agents at once, each with isolation worktree",
            "delegate-runner",
            "review.py",
        ):
            self.assertIn(expected, claude_sess)

        ag_sess = router.render(
            router.decide("Corrige el botón", self.web, client="antigravity", limits=open_session, session="a1"),
            2400,
        )
        for expected in (
            "Auto-orchestrate immediately without asking",
            "orchestrate.py route --all --repo .",
            "orchestrate.py parallel",
            "item-worker subagents with workspace share",
            "delegate-runner",
            "review.py",
            "/swarm",
        ):
            self.assertIn(expected, ag_sess)

        review_txt = router.render(
            router.decide("Revisa este PR", self.web, client="antigravity", limits=open_session, session="r1"),
            2400,
        )
        self.assertIn("Auto-orchestrate immediately without asking", review_txt)
        self.assertIn("review.py", review_txt)
        self.assertNotIn("item-worker", review_txt)

    def test_reinject_preserves_auto_orchestration_after_compaction(self):
        sample = self.root / "reinject-repo"
        standard.init_repo(sample, {"profile": "software", "name": "reinject-repo", "setup_done": True, "description": "Sample."})
        standard.git_add_all(sample)
        text = reinject.context(sample) or ""
        self.assertIn("Auto-orchestration stays active (no asking)", text)
        self.assertIn("orchestrate.py", text)

    def test_every_session_text_reads_the_parallel_limit_from_the_settings(self):
        limit = orchestrate.policy()["concurrency"]["max_parallel"]
        self.assertEqual(session_probe.autopilot.parallel_limit(), limit)
        self.assertIn(f"(up to {limit} via `item-worker`", standard.antigravity_assigned_tasks_skill())
        sample = self.root / "limit-repo"
        standard.init_repo(sample, {"profile": "software", "name": "limit-repo", "setup_done": True, "description": "Sample."})
        standard.git_add_all(sample)
        with mock.patch.object(session_probe.autopilot, "parallel_limit", return_value=7):
            self.assertIn("up to 7 at once", session_probe.context(sample) or "")
            self.assertIn("up to 7)", reinject.context(sample) or "")
        open_session = {"owner": "session", "auto_parallel": True, "auto_local_ai": True, "ask_before_orchestrate": False,
                        "task_ttl_h": 12, "max_context_chars": 2400, "local_only": False, "privacy": "personal-public",
                        "cost_mode": "existing-subscription", "why_local": ""}
        with mock.patch.object(router, "parallel_limit", return_value=7):
            for client in ("claude", "antigravity"):
                text = router.render(router.decide("Corrige el botón", self.web, client=client, limits=open_session, session=client), 2400)
                self.assertIn("up to 7, ", text)

    def test_local_config_fails_closed_on_permission_error(self):
        with mock.patch.object(orchestrate, "load_yaml", side_effect=PermissionError("sandbox blocked")):
            self.assertEqual(orchestrate.local_config(), {})

    def test_claude_project_settings_allowlist_orchestrator_without_unsafe_commands(self):
        cfg = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        allow = cfg["permissions"]["allow"]
        for expected in (
            "Bash(python scripts/orchestrate.py route *)",
            "Bash(python scripts/orchestrate.py delegate *)",
            "Bash(python scripts/orchestrate.py parallel *)",
            "Bash(python scripts/plan_autopilot.py *)",
            "Bash(python scripts/execute.py *)",
            "Bash(python scripts/review.py *)",
            "Bash(python *orchestrate.py delegate *)",
            "Bash(python *plan_autopilot.py *)",
        ):
            self.assertIn(expected, allow)
        for forbidden in ("consent", "merge-opencode", "gh pr merge", "ollama rm", "ollama pull"):
            self.assertFalse(any(forbidden in entry for entry in allow), forbidden)

    def test_agent_cards_and_antigravity_plugin_propagate_auto_orchestration(self):
        out = self.root / "ag-plugin"
        standard.cmd_antigravity_plugin(out)
        delegate_card = (out / "agents" / "delegate-runner.md").read_text(encoding="utf-8")
        item_card = (out / "agents" / "item-worker.md").read_text(encoding="utf-8")
        assigned_skill = (out / "skills" / "assigned-tasks" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("automatically and immediately without asking", delegate_card)
        self.assertIn("Colibri", delegate_card)
        self.assertIn("Never delegate to agy", delegate_card)
        self.assertIn("immediately without asking", item_card)
        self.assertIn("orchestrate.py delegate", item_card)
        self.assertIn("immediately without asking", assigned_skill)
        self.assertIn("parallel", assigned_skill)


if __name__ == "__main__":
    unittest.main()
