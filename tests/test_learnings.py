"""Tests for automatic cross-repo learning capture and standards feedback loop."""
from __future__ import annotations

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

import antigravity_hook  # noqa: E402
import learn_capture  # noqa: E402
import learnings  # noqa: E402
import session_probe  # noqa: E402
import standard  # noqa: E402


def _git_repo(path: Path, is_standards: bool = False) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    if is_standards:
        (path / "base").mkdir(exist_ok=True)
        (path / "base" / "base.yml").write_text("version: 1.25.0\n", encoding="utf-8")
        (path / "profiles").mkdir(exist_ok=True)
    else:
        (path / ".standard.yml").write_text("profile: software\n", encoding="utf-8")
    return path


class LearningsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_home = os.environ.get("STANDARDS_HOME")
        self.old_sup = os.environ.get("STANDARDS_NO_SUPERVISOR")
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        os.environ["STANDARDS_NO_SUPERVISOR"] = "1"
        self.repo_a = _git_repo(self.root / "gcp_pdc_fieldnotes")
        self.repo_b = _git_repo(self.root / "opentutor")
        self.standards_repo = _git_repo(self.root / "standards", is_standards=True)

    def tearDown(self):
        for key, val in (("STANDARDS_HOME", self.old_home), ("STANDARDS_NO_SUPERVISOR", self.old_sup)):
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

    def test_record_deduplicates_across_repos_and_reopens_if_applied_recurs(self):
        first = learnings.record(
            category="error-pattern",
            title="Sandbox permission error on capabilities.json",
            detail="orchestrate.py crashed writing capabilities.json inside sandbox.",
            repo="gcp_pdc_fieldnotes",
            client="antigravity",
            target="scripts/orchestrate.py",
        )
        second = learnings.record(
            category="error-pattern",
            title="Sandbox permission error on capabilities.json",
            detail="Same crash in opentutor when running route --all.",
            repo="opentutor",
            client="claude",
            target="scripts/orchestrate.py",
        )
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(second["occurrences"], 2)
        self.assertEqual(second["repos"], ["gcp_pdc_fieldnotes", "opentutor"])

        self.assertTrue(learnings.apply_learning(first["id"], commit="abc1234"))
        self.assertEqual(learnings.list_learnings(status="open"), [])

        # If it recurs after being marked applied, it reopens automatically.
        third = learnings.record(
            category="error-pattern",
            title="Sandbox permission error on capabilities.json",
            detail="Recurred in a third repo.",
            repo="web-demo",
            client="claude",
        )
        self.assertEqual(third["status"], "open")
        self.assertEqual(third["occurrences"], 3)

    def test_record_refuses_secrets(self):
        synthetic_token = "ghp" + "_" + "a" * 36
        with self.assertRaises(ValueError):
            learnings.record(
                category="error-pattern",
                title="Token failure",
                detail=f"Failed with {synthetic_token}",
                repo="gcp_pdc_fieldnotes",
                client="claude",
            )

    def test_harvest_captures_failed_runs_and_cache_misses_once(self):
        home = Path(os.environ["STANDARDS_HOME"])
        runs = home / "runs"
        runs.mkdir(parents=True)
        (runs / "20261214-100000-aaaaaa.json").write_text(
            json.dumps({
                "state": "timeout",
                "executor": "opencode",
                "model": "opencode/slow-free",
                "repo": str(self.repo_a),
                "error": "timed out after 600s",
            }),
            encoding="utf-8",
        )
        (runs / "20261214-100001-bbbbbb.json").write_text(
            json.dumps({"state": "passed", "executor": "opencode", "model": "opencode/fast-free"}),
            encoding="utf-8",
        )
        (home / "cache-misses.jsonl").write_text(
            json.dumps({
                "at": "2026-12-14T10:05:00+00:00",
                "missed": 24000,
                "reason": "unexplained: the start of the prompt changed",
                "model": "claude-opus",
            }) + "\n",
            encoding="utf-8",
        )
        first = learnings.harvest(self.repo_a, client="claude")
        self.assertEqual(first["captured"], 2)
        second = learnings.harvest(self.repo_a, client="claude")
        self.assertEqual(second["captured"], 0)

        rows = learnings.list_learnings(status="open")
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["category"] == "model-routing" for r in rows))

    def test_capture_from_bash_and_router_and_surface_in_standards_session(self):
        learn_capture.on_bash_post(
            "python scripts/standard.py check .",
            "ERROR README.md: missing Quick start section\n",
            1,
            cwd=self.repo_a,
            session="s1",
            client="claude",
        )
        learn_capture.on_bash_post(
            "python scripts/standard.py check .",
            "ERROR README.md: missing Quick start section\n",
            1,
            cwd=self.repo_b,
            session="s2",
            client="antigravity",
        )
        learn_capture.on_router_decision(
            {
                "intent": "work",
                "recipe": "web-experience",
                "repository": {"name": "gcp_pdc_fieldnotes"},
                "capabilities": [
                    {
                        "capability": "browser-check",
                        "provider": None,
                        "requirement": "Add it with: python scripts/orchestrate.py mcp config playwright --client claude",
                    }
                ],
                "signals": [],
            },
            client="claude",
        )

        # Opening a session in standards automatically surfaces the digest.
        with mock.patch.object(session_probe, "recover"):
            startup = session_probe.context(self.standards_repo, client="claude") or ""
        self.assertIn("Cross-repo learnings waiting for standards", startup)
        self.assertIn("README.md: missing Quick start", startup)
        self.assertIn("Missing capability provider for browser-check", startup)

        # Opening a session in another repo warns about recurring error/rule learnings.
        with mock.patch.object(session_probe, "recover"):
            other_startup = session_probe.context(self.repo_a, client="antigravity") or ""
        self.assertIn("Recurring cross-repo lessons to avoid repeating here", other_startup)
        self.assertIn("README.md: missing Quick start", other_startup)

        # Promoting recurring items appends to docs/improvement-plan.md without duplicates.
        plan = self.standards_repo / "docs" / "improvement-plan.md"
        added_first = learnings.promote(plan, min_count=2)
        self.assertEqual(len(added_first), 1)
        self.assertIn("[learning #", plan.read_text(encoding="utf-8"))
        added_second = learnings.promote(plan, min_count=2)
        self.assertEqual(len(added_second), 0)

    def test_what_the_owner_says_about_a_result_is_kept_and_shown_first(self):
        for text in ("Porque no generas sitio web y aplicaciones de calidad, parecen creadas por novatos", "La portada se ve fea",
                     "no me gusta el menú", "ya te dije que sin guiones", "The page looks ugly"):
            with self.subTest(text):
                self.assertTrue(learn_capture.on_prompt(text, self.repo_a))
        for text in ("Agrega un menú", "¿Está bien así?", "El botón de guardar", "<pasted_content>se ve feo</pasted_content>"):
            with self.subTest(text):
                self.assertFalse(learn_capture.on_prompt(text, self.repo_a))
        for _ in range(9):
            learnings.record("error-pattern", "Tool failure", "x", "opentutor")
        self.assertIn("owner-feedback", learnings.standards_startup_digest().splitlines()[1])
        self.assertIn("owner-feedback", learnings.repo_warnings(self.repo_a.name))
        self.assertNotIn("owner-feedback", learnings.repo_warnings("opentutor"))
        plan = self.root / "plan.md"
        learnings.promote(plan, min_count=1)
        self.assertNotIn("owner-feedback", plan.read_text(encoding="utf-8"))  # the plan is public
        done = subprocess.run([sys.executable, str(ROOT / "hooks" / "route_prompt.py")], text=True, encoding="utf-8", capture_output=True,
                              input=json.dumps({"prompt": "El pie de página quedó horrible", "cwd": str(self.repo_b), "session_id": "p"}))
        self.assertEqual(done.returncode, 0)
        self.assertIn("quedó horrible", learnings.list_learnings(repo="opentutor", category="owner-feedback")[0]["title"])

    def test_resolved_learnings_close_and_open_again_when_they_return(self):
        fixed = learnings.record("error-pattern", "Fixed error", "x", "a")
        old = learnings.record("error-pattern", "Old error", "x", "a")
        said = learnings.record("owner-feedback", "a: se ve feo", "x", "a")
        git = ["git", "-C", str(self.standards_repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run([*git, "checkout", "-q", "-B", "main"], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", f"fix: x\n\nCloses-learning: #{fixed['id']}"], check=True)
        self.assertEqual(learnings.close_resolved(self.standards_repo), {"applied": [fixed["id"]], "expired": []})
        later = learnings.dt.datetime.now(learnings.dt.timezone.utc) + learnings.dt.timedelta(days=31)
        self.assertEqual(learnings.close_resolved(None, now=later)["expired"], [old["id"]])
        self.assertEqual([r["id"] for r in learnings.list_learnings()], [said["id"]])
        for title in ("Fixed error", "Old error"):
            self.assertEqual(learnings.record("error-pattern", title, "x", "a")["status"], "open")

    def test_a_failed_claude_command_is_captured(self):
        groups = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUseFailure"]
        self.assertIn("learn_capture.py", groups[0]["hooks"][0]["command"])
        event = {"hook_event_name": "PostToolUseFailure", "tool_name": "Bash", "cwd": str(self.repo_a), "session_id": "s",
                 "tool_input": {"command": "python app.py"}, "error": "Exit code 1\nModuleNotFoundError: No module named 'pydantic'"}
        subprocess.run([sys.executable, str(ROOT / "hooks" / "learn_capture.py"), "bash"], input=json.dumps(event), text=True, check=True)
        self.assertEqual([r["title"] for r in learnings.list_learnings()], ["Missing Python module: pydantic"])

    def test_antigravity_plugin_bundles_model_gate_and_learnings_hooks(self):
        out = self.root / "ag-plugin"
        standard.cmd_antigravity_plugin(out)
        self.assertTrue((out / "skills" / "repo-setup" / "standard" / "scripts" / "learnings.py").is_file())
        self.assertTrue((out / "hooks" / "model_gate.py").is_file())
        self.assertTrue((out / "hooks" / "learn_capture.py").is_file())
        hooks_cfg = json.loads((out / "hooks.json").read_text(encoding="utf-8"))["standards"]
        pre_matchers = [g["matcher"] for g in hooks_cfg["PreToolUse"]]
        post_matchers = [g["matcher"] for g in hooks_cfg["PostToolUse"]]
        self.assertIn("invoke_subagent", pre_matchers)
        self.assertIn("run_command", post_matchers)

        # Antigravity PostToolUse on run_command captures error patterns automatically.
        antigravity_hook.handle_post_tool({
            "cwd": str(self.repo_a),
            "conversationId": "ag-learn",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "python app.py"}},
            "toolResult": "Traceback...\nModuleNotFoundError: No module named 'pydantic'\nCommand exited with code 1",
        })
        rows = learnings.list_learnings(category="error-pattern")
        self.assertEqual(len(rows), 1)
        self.assertIn("pydantic", rows[0]["title"])


if __name__ == "__main__":
    unittest.main()
