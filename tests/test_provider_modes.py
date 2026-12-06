"""Tests for dual provider modes (claude-code | antigravity), unified hook checks, and bidirectional handoff."""
from __future__ import annotations

import contextlib
import copy
import json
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
sys.path.insert(0, str(ROOT / "tests"))

import antigravity_hook  # noqa: E402
import handoff  # noqa: E402
import memory  # noqa: E402
import orchestrate  # noqa: E402
import route_prompt  # noqa: E402
import session_probe  # noqa: E402
import standard  # noqa: E402
import verify  # noqa: E402


class ProviderModeResolutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_home = os.environ.get("STANDARDS_HOME")
        self.old_mode = os.environ.get("STANDARDS_PROVIDER_MODE")
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        os.environ.pop("STANDARDS_PROVIDER_MODE", None)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("STANDARDS_HOME", None)
        else:
            os.environ["STANDARDS_HOME"] = self.old_home
        if self.old_mode is None:
            os.environ.pop("STANDARDS_PROVIDER_MODE", None)
        else:
            os.environ["STANDARDS_PROVIDER_MODE"] = self.old_mode

    def test_roles_resolve_per_mode_without_credential_crossover(self):
        cc = orchestrate.resolve_all_roles(mode="claude-code")
        ag = orchestrate.resolve_all_roles(mode="antigravity")

        self.assertEqual((cc["executor"], cc["scope"]), ("claude-code", "claude-code-native"))
        self.assertEqual((ag["executor"], ag["scope"]), ("antigravity", "antigravity-native"))
        self.assertEqual(cc["shared_local"], ag["shared_local"])
        self.assertIn("qwen3.5:4b", cc["shared_local"]["prefer"])

        expected_cc = {
            "daily-default": "sonnet",
            "deep-reasoning": "opus",
            "fast-execution": "sonnet",
            "fast-fallback": "haiku",
            "second-opinion": "opus",
        }
        expected_ag = {
            "daily-default": "gemini-pro-orchestrator-neon",
            "deep-reasoning": "gemini-4-neon-high",
            "fast-execution": "gemini-4-hydrogen-medium",
            "fast-fallback": "gemini-3.8-flash-medium",
            "second-opinion": "gpt-oss-120b-medium",
        }
        for role, model in expected_cc.items():
            self.assertEqual(cc["roles"][role]["model"], model)
        for role, model in expected_ag.items():
            self.assertEqual(ag["roles"][role]["model"], model)

    def test_mode_precedence_and_cli_persistence(self):
        self.assertEqual(orchestrate.active_provider_mode(), ("claude-code", "orchestration.yml"))

        cli_save = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "orchestrate.py"), "mode", "antigravity", "--save", "--json"],
            capture_output=True, text=True, check=True, timeout=30,
        )
        saved = json.loads(cli_save.stdout)
        self.assertEqual(saved["mode"], "antigravity")
        self.assertEqual(orchestrate.active_provider_mode(), ("antigravity", "local.yml"))

        os.environ["STANDARDS_PROVIDER_MODE"] = "claude-code"
        self.assertEqual(orchestrate.active_provider_mode(), ("claude-code", "STANDARDS_PROVIDER_MODE"))
        self.assertEqual(orchestrate.active_provider_mode(override="antigravity"), ("antigravity", "flag"))

        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "orchestrate.py"), "consent", "--provider-mode", "claude-code"],
            capture_output=True, text=True, check=True, timeout=30,
        )
        os.environ.pop("STANDARDS_PROVIDER_MODE", None)
        self.assertEqual(orchestrate.active_provider_mode(), ("claude-code", "local.yml"))

    def test_verify_settings_passes_and_rejects_cross_scope_leakage(self):
        rows = verify.check_settings(ROOT)
        by_id = {r["id"]: r for r in rows}
        self.assertEqual(by_id["S.orchestration-policy"]["status"], "PASS", by_id["S.orchestration-policy"])
        self.assertEqual(by_id["S.model-catalog"]["status"], "PASS", by_id["S.model-catalog"])

        # Cross-scope model in provider_modes must fail resolve_role.
        bad_conf = copy.deepcopy(orchestrate.policy())
        bad_conf["provider_modes"]["modes"]["claude-code"]["roles"]["second-opinion"]["model"] = "claude-opus-5-5-high"
        with self.assertRaises(ValueError):
            orchestrate.resolve_role("second-opinion", mode="claude-code", conf=bad_conf)


class UnifiedHookCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_home = os.environ.get("STANDARDS_HOME")
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        self.repo = self.root / "project"
        standard.init_repo(self.repo, {"profile": "software", "name": "project", "setup_done": True, "description": "Sample."})
        standard.git_add_all(self.repo)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("STANDARDS_HOME", None)
        else:
            os.environ["STANDARDS_HOME"] = self.old_home

    def test_check_wrapper_runs_guard_secret_scan_and_style(self):
        clean_file = self.repo / "src" / "clean.py"
        clean_file.parent.mkdir(parents=True, exist_ok=True)
        clean_file.write_text("value = 1\n", encoding="utf-8")
        ok = subprocess.run(
            [
                sys.executable, str(ROOT / "hooks" / "antigravity_hook.py"), "check",
                "--cwd", str(self.repo),
                "--command", "git status",
                "--file", str(clean_file),
                "--style",
                "--json",
            ],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ok_data = json.loads(ok.stdout)
        self.assertEqual(ok_data["decision"], "allow")
        self.assertEqual([c["hook"] for c in ok_data["checks"]], ["guard", "secret_scan", "style"])
        self.assertIn("Direct answer style", ok_data["checks"][2]["lines"])

        secret_file = self.repo / "src" / "leak.py"
        secret_file.write_text('TOKEN = "ghp_' + "A" * 38 + '"\n', encoding="utf-8")
        denied = subprocess.run(
            [
                sys.executable, str(ROOT / "hooks" / "antigravity_hook.py"), "check",
                "--cwd", str(self.repo),
                "--file", str(secret_file),
                "--json",
            ],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(denied.returncode, 2)
        self.assertEqual(json.loads(denied.stdout)["decision"], "deny")

        ask = antigravity_hook.run_checks(self.repo, command="git push --force origin main")
        self.assertEqual(ask["decision"], "force_ask")

    def test_reinject_handler_restores_rules_and_forgets_context_log(self):
        res = antigravity_hook.dispatch("reinject", {"conversationId": "ag-compact", "cwd": str(self.repo)})
        steps = res.get("injectSteps") or []
        self.assertEqual(len(steps), 1)
        msg = steps[0]["systemMessage"]["systemMessage"]
        self.assertIn("AGENTS.md", msg)


class BidirectionalHandoverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_env = {
            k: os.environ.get(k)
            for k in ("STANDARDS_HOME", "STANDARDS_NO_SUPERVISOR", "STANDARDS_NO_PEERBOX", "CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT")
        }
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        os.environ["STANDARDS_NO_SUPERVISOR"] = "1"
        os.environ["STANDARDS_NO_PEERBOX"] = "1"
        os.environ["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
        os.environ["PLUGIN_ROOT"] = str(ROOT)
        self.repo = self.root / "project"
        standard.init_repo(self.repo, {"profile": "software", "name": "project", "setup_done": True, "description": "Sample."})
        standard.git_add_all(self.repo)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "init"],
                       cwd=self.repo, check=True)
        (self.repo / "src").mkdir(exist_ok=True)
        (self.repo / "src" / "work.py").write_text("x = 1\n", encoding="utf-8")

    def tearDown(self):
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_handover_and_resume_claude_to_antigravity_and_back(self):
        plan_dir = self.repo / ".git" / "standards" / "plans"
        plan_dir.mkdir(parents=True, exist_ok=True)
        plan_file = plan_dir / "plan-1.json"
        plan_file.write_text(json.dumps({"plan_id": "plan-1", "goal": "Finish parser parity"}), encoding="utf-8")

        # 1. Claude Code hits quota -> handover to Antigravity.
        ho_ag = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "handoff.py"), "handover",
                "--repo", str(self.repo),
                "--from", "claude-code",
                "--to", "antigravity",
                "--title", "Continue parser refactor",
                "--summary", "Step 1 done; src/work.py modified locally",
                "--next", "Implement step 2 in src/work.py and run unit tests",
                "--allow", "src/work.py",
                "--verify", "python -m unittest discover -s tests",
                "--plan", "plan-1",
                "--json",
            ],
            capture_output=True, text=True, check=True, timeout=30,
        )
        created_ag = json.loads(ho_ag.stdout)
        self.assertEqual(created_ag["assigned_by"], "claude-code")
        self.assertEqual(created_ag["assigned_to"], "antigravity")
        self.assertEqual(created_ag["context"]["plan_id"], "plan-1")
        self.assertTrue(created_ag["context"]["head"])
        self.assertIn("src/work.py", "\n".join(created_ag["context"]["status_lines"]))
        self.assertIsNotNone(created_ag["context"].get("memory_id"))

        # Memory DB captured the handover summary.
        with contextlib.closing(memory.connect()) as mdb:
            mem_rows = mdb.execute("SELECT text, source FROM entries WHERE id = ?", (created_ag["context"]["memory_id"],)).fetchall()
        self.assertEqual(len(mem_rows), 1)
        self.assertIn("Continue parser refactor", mem_rows[0][0])
        self.assertEqual(mem_rows[0][1], "tool")

        # Antigravity resumes in one step via `handoff.py resume --start`.
        res_ag = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "handoff.py"), "resume",
                "--repo", str(self.repo),
                "--for", "antigravity",
                "--start",
                "--json",
            ],
            capture_output=True, text=True, check=True, timeout=30,
        )
        bundle_ag = json.loads(res_ag.stdout)
        self.assertEqual(bundle_ag["client"], "antigravity")
        self.assertEqual(bundle_ag["tasks"][0]["id"], created_ag["id"])
        self.assertEqual(bundle_ag["tasks"][0]["state"], "in_progress")
        rendered_ag = handoff.render_resume(bundle_ag)
        self.assertIn("plan-1", rendered_ag)
        self.assertIn("Implement step 2 in src/work.py", rendered_ag)

        handoff.update_task(created_ag["id"], "done", commit_sha="def5678", result="step 2 done")

        # 2. Antigravity hits quota -> handover back to Claude Code.
        ho_cc = handoff.handover(
            self.repo,
            from_client="antigravity",
            to_client="claude-code",
            title="Finish step 3 verification",
            summary="Step 2 committed",
            next_step="Run final check and merge",
            verify="python scripts/standard.py selftest",
            plan_ref="plan-1",
        )
        self.assertEqual(ho_cc["assigned_to"], "claude-code")

        probe = session_probe.context(self.repo, client="claude") or ""
        self.assertIn(f"Antigravity handed over 1 task(s) for this repository ({ho_cc['id']})", probe)

        with mock.patch("sys.stdin", new=__import__("io").StringIO(json.dumps({
            "cwd": str(self.repo),
            "session_id": "cc-resume-1",
            "prompt": "continuar con las tareas asignadas",
        }))), mock.patch("sys.stdout", new_callable=__import__("io").StringIO) as fake_out:
            rc = route_prompt.main()
        self.assertEqual(rc, 0)
        hook_out = json.loads(fake_out.getvalue())
        ctx = hook_out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Provider handover active for claude-code", ctx)
        self.assertIn(ho_cc["id"], ctx)
        self.assertIn("Run final check and merge", ctx)


if __name__ == "__main__":
    unittest.main()
