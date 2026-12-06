"""Unit tests for the verification and orchestration scripts. Run: python -m unittest discover -s tests"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "hooks"))

import autopilot  # noqa: E402
import bench_tasks  # noqa: E402
import evidence  # noqa: E402
import memory  # noqa: E402
import orchestrate  # noqa: E402
import preserve  # noqa: E402
import safe_patch  # noqa: E402
import session_probe  # noqa: E402
import standard  # noqa: E402


def git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@localhost", "-C", str(repo), *args],
                   check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="std-test-"))
        self.old_home = os.environ.get("STANDARDS_HOME")
        os.environ["STANDARDS_HOME"] = str(self.tmp / "home")

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("STANDARDS_HOME", None)
        else:
            os.environ["STANDARDS_HOME"] = self.old_home
        subprocess.run(["git", "worktree", "prune"], cwd=self.tmp, capture_output=True, check=False)

    def repo(self, name="repo"):
        path = self.tmp / name
        path.mkdir()
        (path / "a.txt").write_text("one\n", encoding="utf-8")
        git(path, "init", "-q")
        git(path, "add", "-A")
        git(path, "commit", "-q", "-m", "init")
        return path


class Autopilot(Base):
    def test_linked_worktree(self):
        repo = self.repo()
        linked = self.tmp / "linked"
        git(repo, "worktree", "add", "-q", "-b", "auto", str(linked))
        self.assertTrue((linked / ".git").is_file())
        (linked / "docs").mkdir()
        (linked / "docs" / "improvement-plan.md").write_text("- [ ] next item\n", encoding="utf-8")
        hook = {"cwd": str(linked / "docs"), "session_id": f"t-{os.getpid()}"}
        self.assertIsNone(autopilot.decide(hook))
        marker = Path(subprocess.run(["git", "-C", str(linked), "rev-parse", "--git-path", "standard-autopilot"],
                                     capture_output=True, text=True, check=True).stdout.strip())
        marker = marker if marker.is_absolute() else linked / marker
        marker.write_text("", encoding="utf-8")
        self.assertEqual(autopilot.repository_root(linked / "docs").resolve(), linked.resolve())
        decision = autopilot.decide(hook)
        self.assertEqual(decision["decision"], "block")
        self.assertIn("1 pending", decision["reason"])


class Timeouts(Base):
    def test_a_timeout_also_stops_the_child_that_holds_the_pipe(self):
        child = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); time.sleep(60)"
        result = orchestrate.run([sys.executable, "-c", child], timeout=2)
        self.assertTrue(result["timeout"])
        self.assertLess(result["seconds"], 25)


class WorkingFolder(Base):
    def test_pwd_follows_the_folder_the_command_runs_in(self):
        result = orchestrate.run([sys.executable, "-c", "import os; print(os.environ.get('PWD'))"], cwd=self.tmp,
                                 env={**os.environ, "PWD": "/somewhere/else"})
        self.assertEqual(result["stdout"].strip(), str(self.tmp))


class Route(Base):
    caps = {"ollama": {"up": False}, "opencode": {"path": "/bin/opencode"}}

    def local(self, cls="personal-public", **extra):
        return {"folders": [{"path": str(self.tmp), "class": cls, **extra}],
                "free_models": [{"id": "opencode/glm-5.3-flash-free", "checked": dt.date.today().isoformat()}]}

    def test_tools_first(self):
        self.assertEqual(orchestrate.route("lint", self.tmp, local={}, caps=self.caps)["executor"], "tools")

    def test_small_edit_goes_to_opencode(self):
        decision = orchestrate.route("edit-small", self.tmp, local=self.local(), caps=self.caps)
        self.assertEqual((decision["executor"], decision["model"]), ("opencode", "opencode/glm-5.3-flash-free"))

    def test_a_model_opencode_no_longer_lists_is_not_routed(self):
        local = self.local()
        local["free_models"].append({"id": "opencode/deepseek-v4.1-flash-free", "checked": dt.date.today().isoformat()})
        caps = {**self.caps, "opencode": {"path": "/bin/opencode", "models": ["opencode/deepseek-v4.1-flash-free"]}}
        decision = orchestrate.route("edit-small", self.tmp, local=local, caps=caps)
        self.assertEqual(decision["model"], "opencode/deepseek-v4.1-flash-free")
        caps["opencode"]["models"] = ["opencode/glm-5.3-flash"]
        decision = orchestrate.route("edit-small", self.tmp, local=local, caps=caps)
        self.assertNotEqual(decision["executor"], "opencode")
        self.assertIn("does not list opencode/glm-5.3-flash-free any more", json.dumps(decision))

    def test_a_blocked_route_names_every_reason(self):
        local = self.local()
        local["free_models"].append({"id": "opencode/deepseek-v4.1-flash-free", "checked": dt.date.today().isoformat()})
        caps = {**self.caps, "opencode": {"path": "/bin/opencode", "models": ["opencode/deepseek-v4.1-flash-free"]}}
        decision = orchestrate.route("edit-small", self.tmp, local=local, caps=caps, mode="local-only")
        why = next(item["why"] for item in decision["rejected"] if item["executor"] == "opencode")
        self.assertIn("does not list opencode/glm-5.3-flash-free any more", why)
        self.assertIn("local-only", why)

    def test_bench_history_picks_the_model(self):
        local = self.local()
        local["free_models"].append({"id": "opencode/deepseek-v4.1-flash-free", "checked": dt.date.today().isoformat()})
        rows = [{"task": "fix-bug", "executor": "opencode", "model": m, "seconds": s, "verified": True}
                for m, s in (("opencode/glm-5.3-flash-free", 24), ("opencode/deepseek-v4.1-flash-free", 21))] * 3
        rows.append({"task": "fix-bug", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 5, "verified": True})
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        decision = orchestrate.route("fix-test", self.tmp, local=local, caps=self.caps)
        self.assertEqual(decision["model"], "opencode/deepseek-v4.1-flash-free")
        self.assertIn("measured on this machine", " ".join(decision["reasons"]))

    def test_a_model_that_needs_retries_ranks_by_seconds_per_accepted_result(self):
        local = self.local()
        local["free_models"].append({"id": "opencode/deepseek-v4.1-flash-free", "checked": dt.date.today().isoformat()})
        flaky = [{"task": "fix-bug", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 20,
                  "verified": ok} for ok in (True, True, True, True, False)]
        steady = [{"task": "fix-bug", "executor": "opencode", "model": "opencode/deepseek-v4.1-flash-free", "seconds": 22,
                   "verified": True}] * 5
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in flaky + steady) + "\n", encoding="utf-8")
        summary = {r["model"]: r for r in orchestrate.summarize_bench(orchestrate.bench_rows())}
        self.assertEqual(summary["opencode/glm-5.3-flash-free"]["seconds_per_accepted"], 25.0)
        decision = orchestrate.route("fix-test", self.tmp, local=local, caps=self.caps)
        self.assertEqual(decision["model"], "opencode/deepseek-v4.1-flash-free")
        self.assertIn("per accepted result", " ".join(decision["reasons"]))

    def test_tokens_break_a_tie_only_when_every_run_reported_them(self):
        def rows(tokens, reported=True):
            return [{"task": "fix-bug", "seconds": 10, "verified": True,
                     "usage": {"input_tokens": tokens, "output_tokens": 100} if reported else {}}] * 3
        light, heavy = orchestrate.per_accepted(rows(900)), orchestrate.per_accepted(rows(5000))
        self.assertEqual((light, heavy), ((10, 1000), (10, 5100)))
        self.assertLess(orchestrate.efficiency_key({"seconds_per_accepted": 10, "tokens_per_accepted": 1000}),
                        orchestrate.efficiency_key({"seconds_per_accepted": 10, "tokens_per_accepted": 5100}))
        mixed = rows(900)[:2] + rows(0, reported=False)[:1]
        self.assertEqual(orchestrate.per_accepted(mixed), (10, None))

    def test_a_failed_specific_class_is_not_rescued_by_a_broader_one(self):
        def rows(task, model, ok):
            return [{"task": task, "executor": "ollama", "model": model, "seconds": 5, "verified": ok,
                     "grader": bench_tasks.grader_version(task)}] * 3
        history = (rows("classify", "a:1b", True) + rows("summarize", "a:1b", False)
                   + rows("classify", "b:1b", True) + rows("classify", "c:1b", True) + rows("summarize", "c:1b", True))
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in history) + "\n", encoding="utf-8")
        passed = orchestrate.measured_models("summarize-short", orchestrate.policy())
        self.assertEqual({key[1]: row["task"] for key, row in passed.items()}, {"b:1b": "classify", "c:1b": "summarize"})
        self.assertEqual(len(orchestrate.measured_models("classify", orchestrate.policy())), 3)

    def test_old_runs_and_other_identities_do_not_count(self):
        now = dt.datetime.now(dt.timezone.utc)
        def row(executor, days=1, **hardware):
            return {"task": "fix-bug", "executor": executor, "model": "m", "seconds": 5, "verified": True,
                    "date": (now - dt.timedelta(days=days)).isoformat(), "hardware": hardware}
        current = {"opencode": "1.4.2", "gpu": {"name": "RTX A"}}
        keep = orchestrate.fresh_rows([row("opencode", opencode="1.4.9"), row("opencode", 31, opencode="1.4.9"),
                                       row("opencode", opencode="1.5.0"), row("ollama", gpu={"name": "RTX A"}),
                                       row("ollama", gpu={"name": "RTX B"}), row("opencode", opencode=None)], 30, current, now)
        self.assertEqual([(r["executor"], r["hardware"]) for r in keep],
                         [("opencode", {"opencode": "1.4.9"}), ("ollama", {"gpu": {"name": "RTX A"}}), ("opencode", {"opencode": None})])
        legacy = {"task": "fix-bug", "executor": "opencode", "model": "m", "seconds": 5, "verified": True}
        self.assertEqual(orchestrate.fresh_rows([legacy], 30, current, now), [legacy])

    def test_models_lifecycle_states_and_expiry(self):
        now = dt.datetime.now(dt.timezone.utc)
        stamp = (now - dt.timedelta(days=10)).isoformat()
        rows = [{"task": "classify", "executor": "ollama", "model": "a:1b", "seconds": 5, "verified": True, "date": stamp,
                 "grader": bench_tasks.grader_version("classify")}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        found = [{"executor": "ollama", "model": "a:1b", "status": "eligible", "tasks": ["classify"]},
                 {"executor": "ollama", "model": "b:1b", "status": "eligible", "tasks": ["classify"]},
                 {"executor": "ollama", "model": "c:1b", "status": "unknown-cost", "tasks": []}]
        table = {(r["task"], r["model"]): r for r in orchestrate.model_states(found, orchestrate.policy(), now)}
        tested = table[("classify", "a:1b")]
        self.assertEqual((tested["tested"], tested["authorized"]), ("yes (classify)", "yes"))
        self.assertEqual(tested["expires"], (dt.datetime.fromisoformat(stamp) + dt.timedelta(days=30)).date().isoformat())
        self.assertEqual(table[("classify", "b:1b")]["tested"], "no")
        self.assertNotIn(("classify", "c:1b"), table)

    def test_a_model_that_failed_the_class_is_not_a_model_nobody_measured(self):
        def rows(model, verified, n):
            return [{"task": "fix-bug", "executor": "colibri", "model": model, "seconds": 600, "verified": verified,
                     "grader": bench_tasks.grader_version("fix-bug")}] * n
        history = rows("colibri/slow", False, 2) + rows("colibri/once", False, 1) + rows("colibri/good", True, 3)
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in history) + "\n", encoding="utf-8")
        conf = orchestrate.policy()
        conf["limits"]["max_p90_s"] = {}
        failed = orchestrate.failed_models("edit-small", conf)
        self.assertEqual({key[1] for key in failed}, {"colibri/slow"})
        self.assertEqual({key[1] for key in orchestrate.measured_models("edit-small", conf)}, {"colibri/good"})

    def test_a_proven_local_ollama_model_is_a_candidate_of_the_opencode_executor(self):
        conf = orchestrate.policy()
        stats = {"runs": 3, "pass_rate": 1.0, "p50_s": 300.0}
        caps = {"opencode": {"path": "opencode"}}
        measured = {("opencode", "ollama/m:9b"): stats}
        ok, _, model = orchestrate.eligible("opencode", "edit-small", Path("."), 0, conf, {}, caps, measured,
                                            "local-only", False, {}, set())
        self.assertEqual((ok, model), (True, "ollama/m:9b"))
        ok, _, model = orchestrate.eligible("opencode", "edit-small", Path("."), 0, conf, {}, caps, {},
                                            "local-only", False, {}, set())
        self.assertFalse(ok)

    def test_models_lists_a_proven_model_the_coverage_does_not_know(self):
        rows = [{"task": "fix-bug", "executor": "opencode", "model": "ollama/m:9b", "seconds": 300, "verified": True,
                 "date": dt.datetime.now(dt.timezone.utc).isoformat(), "grader": bench_tasks.grader_version("fix-bug")}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        table = {(r["task"], r["model"]): r for r in orchestrate.model_states([], orchestrate.policy())}
        row = table[("edit-small", "ollama/m:9b")]
        self.assertEqual((row["tested"], row["discovered"]), ("yes (fix-bug)", "not in the coverage"))

    def test_a_p90_over_the_ceiling_does_not_prove_the_model_and_the_route_says_why(self):
        rows = [{"task": "classify", "executor": "ollama", "model": "a:1b", "seconds": s, "verified": True,
                 "date": dt.datetime.now(dt.timezone.utc).isoformat()} for s in (5, 6, 90)]
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        conf = orchestrate.policy()
        self.assertIn(("ollama", "a:1b"), orchestrate.measured_models("classify", conf))
        conf["limits"]["max_p90_s"] = {"classify": 30}
        self.assertEqual(orchestrate.measured_models("classify", conf), {})
        self.assertIn(("ollama", "a:1b"), orchestrate.slow_models("classify", conf))
        self.assertIn(("ollama", "a:1b"), orchestrate.measured_models("summarize-short", conf))
        self.assertNotIn("classify", orchestrate.policy()["limits"]["max_p90_s"])
        caps = {"ollama": {"up": True, "models": ["a:1b"], "loaded": [], "remote": []}}
        decision = orchestrate.route("classify", self.tmp, conf=conf, local=self.local(), caps=caps)
        self.assertIn("does not count as proven: p90", " ".join(decision["reasons"]))

    def test_expiring_evidence_lists_what_lapses_within_the_window(self):
        now = dt.datetime.now(dt.timezone.utc)

        def row(model, age, executor="ollama"):
            return {"task": "classify", "executor": executor, "model": model, "seconds": 5, "verified": True,
                    "date": (now - dt.timedelta(days=age)).isoformat()}
        rows = [row("a:1b", 27), row("b:1b", 10), row("c:1b", 40), row("t", 27, "tools")]
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        found = orchestrate.expiring_evidence(orchestrate.policy(), 7)
        self.assertEqual([(t, e, m) for t, e, m, _ in found], [("classify", "ollama", "a:1b")])
        self.assertEqual(orchestrate.policy()["limits"]["refresh_before_days"], 7)

    def test_stale_history_does_not_prove_a_model(self):
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=90)).isoformat()
        rows = [{"task": "classify", "executor": "ollama", "model": "a:1b", "seconds": 5, "verified": True, "date": old,
                 "grader": bench_tasks.grader_version("classify")}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(orchestrate.measured_models("classify", orchestrate.policy()), {})

    def test_runs_graded_by_an_older_rule_do_not_count(self):
        old = [{"task": "summarize", "executor": "ollama", "model": "a:1b", "seconds": 5, "verified": False}] * 3
        new = [{"task": "summarize", "executor": "ollama", "model": "a:1b", "seconds": 6, "verified": True}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in old) + "\n", encoding="utf-8")
        for row in new:
            orchestrate.append_bench(dict(row))
        rows = orchestrate.bench_rows()
        self.assertEqual((len(rows), len(orchestrate.current_rows(rows))), (6, 3))
        summary = orchestrate.summarize_bench(rows)[0]
        self.assertEqual((summary["runs"], summary["pass_rate"]), (3, 1.0))
        self.assertIn(("ollama", "a:1b"), orchestrate.measured_models("summarize-short", orchestrate.policy()))
        classify = [{"task": "classify", "executor": "ollama", "model": "a:1b", "seconds": 5, "verified": True}]
        self.assertEqual(len(orchestrate.current_rows(classify)), 1)

    def test_risk_and_size_block_without_proof(self):
        yellow = orchestrate.route("edit-small", self.tmp, risk="yellow", local=self.local(), caps=self.caps)
        self.assertEqual(yellow["executor"], "blocked")
        self.assertEqual(yellow["review"], "owner")
        self.assertEqual(orchestrate.route("edit-small", self.tmp, files=9, local=self.local(), caps=self.caps)["executor"], "blocked")

    def test_private_needs_explicit_consent(self):
        self.assertEqual(orchestrate.route("edit-small", self.tmp, local=self.local("personal-private"), caps=self.caps)["executor"], "blocked")
        allowed = self.local("personal-private", allow_remote_free=True)
        self.assertEqual(orchestrate.route("edit-small", self.tmp, local=allowed, caps=self.caps)["executor"], "opencode")

    def test_repository_can_only_be_stricter(self):
        (self.tmp / ".standard.yml").write_text("privacy: work\n", encoding="utf-8")
        self.assertEqual(orchestrate.privacy_class(self.tmp, orchestrate.policy(), self.local())[0], "work")
        (self.tmp / ".standard.yml").write_text("privacy: personal-public\n", encoding="utf-8")
        self.assertEqual(orchestrate.privacy_class(self.tmp, orchestrate.policy(), self.local("restricted"))[0], "restricted")

    def test_a_worktree_outside_the_owner_folders_keeps_the_class_of_its_repository(self):
        repo = self.repo()
        wt = Path(tempfile.mkdtemp(prefix="std-wt-")) / "wt"
        self.addCleanup(shutil.rmtree, wt.parent, ignore_errors=True)
        git(repo, "worktree", "add", "-q", str(wt))
        local = {"folders": [{"path": str(repo), "class": "personal-public"}]}
        self.assertEqual(orchestrate.privacy_class(wt, orchestrate.policy(), local), ("personal-public", "owner file"))

    def test_a_worktree_of_a_restricted_repository_inside_a_public_folder_stays_restricted(self):
        repo = self.repo()
        wt = Path(tempfile.mkdtemp(prefix="std-wt-")) / "wt"
        self.addCleanup(shutil.rmtree, wt.parent, ignore_errors=True)
        git(repo, "worktree", "add", "-q", str(wt))
        local = {"folders": [{"path": str(repo), "class": "restricted"},
                             {"path": str(wt.parent), "class": "personal-public"}]}
        self.assertEqual(orchestrate.privacy_class(wt, orchestrate.policy(), local)[0], "restricted")


class TaskPreferences(Base):
    """Model choice per task type: an available model that is approved for the task, never a speech or embedding model,
    never a model that is only installed or only in the catalog, and the general list when a task type has none."""

    CATALOG = {"models": [
        {"id": "whisper:small", "executor": "ollama", "kind": "speech"},
        {"id": "qwen3-embedding:0.6b", "executor": "ollama", "capabilities": ["embedding"]},
        {"id": "granite4.1:3b", "executor": "ollama", "try_first": ["extract"]}]}

    def setUp(self):
        super().setUp()
        names = ["granite4.1:3b", "qwen2.5:7b", "qwen3-embedding:0.6b", "qwen3.5:4b", "qwen3.5:9b", "whisper:small"]
        self.caps = {"ollama": {"up": True, "models": names, "loaded": [], "remote": []}}

    def route(self, task, conf=None):
        return orchestrate.route(task, self.tmp, conf=conf or orchestrate.policy(), local={}, caps=self.caps, mode="local-only",
                                 catalog=self.CATALOG, cool={})

    def test_extraction_picks_an_available_chat_model_and_leaves_speech_and_embeddings_out(self):
        conf = orchestrate.policy()
        conf["executors"]["ollama"]["prefer_by_task"]["extract-short"] = ["whisper:small", "qwen3-embedding:0.6b", "qwen3.5:4b"]
        decision = self.route("extract-short", conf)
        self.assertEqual((decision["executor"], decision["model"]), ("ollama", "qwen3.5:4b"))
        passed = {item["model"]: item["why"] for item in decision["rejected_models"]}
        self.assertIn("answers no chat", passed["whisper:small"])
        self.assertIn("answers no chat", passed["qwen3-embedding:0.6b"])

    def test_a_model_that_failed_the_class_is_passed_over_with_the_reason(self):
        rows = [{"task": "extract", "executor": "ollama", "model": "qwen3.5:4b", "seconds": 4, "verified": False,
                 "date": dt.datetime.now(dt.timezone.utc).isoformat(), "grader": bench_tasks.grader_version("extract")}] * 2
        orchestrate.bench_file().write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        decision = self.route("extract-short")
        self.assertEqual(decision["model"], "qwen2.5:7b")
        self.assertIn("failed the bench class extract (0 of 2 runs accepted)",
                      next(i["why"] for i in decision["rejected_models"] if i["model"] == "qwen3.5:4b"))

    def test_a_model_only_installed_or_only_in_the_catalog_is_never_chosen(self):
        for task in ("extract-short", "classify", "docs-small", "web-copy"):
            decision = self.route(task)
            self.assertNotEqual(decision["model"], "granite4.1:3b", task)
            self.assertNotIn("granite4.1:3b", [i["model"] for i in decision["rejected_models"]], task)

    def test_without_a_list_of_its_own_a_task_type_inherits_the_general_one(self):
        oconf = orchestrate.policy()["executors"]["ollama"]
        self.assertEqual(orchestrate.preferred_models(oconf, "docs-small"), (oconf["prefer"], "executors.ollama.prefer"))
        self.assertEqual(orchestrate.preferred_models(oconf, "extract-short")[1], "executors.ollama.prefer_by_task.extract-short")
        old = orchestrate.policy()
        del old["executors"]["ollama"]["prefer_by_task"]
        self.assertEqual(orchestrate.preferred_models(old["executors"]["ollama"], "extract-short")[0], old["executors"]["ollama"]["prefer"])
        self.assertEqual(self.route("extract-short", old)["model"], "qwen3.5:4b")


class CostAndData(Base):
    caps = {"ollama": {"up": False}, "opencode": {"path": "/bin/opencode"}}
    ollama = {"up": True, "models": ["qwen3.5:4b", "qwen3-embedding:0.6b"], "loaded": [], "remote": []}

    def local(self, cls="personal-public", models=("opencode/glm-5.3-flash-free",), **extra):
        today = dt.date.today().isoformat()
        return {"folders": [{"path": str(self.tmp), "class": cls, "allow_remote_free": True}],
                "free_models": [{"id": m, "checked": today} for m in models], **extra}

    def route(self, task, **kwargs):
        kwargs.setdefault("local", self.local())
        kwargs.setdefault("caps", self.caps)
        return orchestrate.route(task, self.tmp, **kwargs)

    def test_unknown_task_never_reaches_claude_in_a_free_mode(self):
        for mode in (None, "free-strict", "existing-subscription"):
            blocked = self.route("no-such-task", mode=mode)
            self.assertEqual(blocked["executor"], "blocked", mode)
        self.assertIn("classify the task type or ask the planner", " ".join(blocked["reasons"]))
        self.assertEqual(self.route("no-such-task", local=self.local("restricted"))["executor"], "blocked")

    def test_planner_types_route_to_the_planner_and_review_deep_stays_blocked(self):
        for task in ("plan", "web-direction"):
            for mode in (None, "free-strict", "existing-subscription"):
                decision = self.route(task, mode=mode)
                self.assertEqual(decision["executor"], "planner", (task, mode))
                self.assertIn("planner work: the owner asks Claude directly", decision["reasons"])
        self.assertEqual(self.route("review-deep", mode="free-strict")["executor"], "blocked")
        self.assertEqual(self.route("review-deep")["executor"], "blocked")

    def test_free_strict_keeps_the_free_path(self):
        decision = self.route("edit-small", mode="free-strict")
        self.assertEqual((decision["executor"], decision["model"]), ("opencode", "opencode/glm-5.3-flash-free"))
        self.assertEqual(self.route("lint", mode="local-only")["executor"], "tools")

    def test_local_only_sends_nothing_out(self):
        self.assertEqual(self.route("edit-small", mode="local-only")["executor"], "blocked")
        caps = {"ollama": self.ollama, "opencode": {"path": "/bin/opencode"}}
        decision = self.route("classify", mode="local-only", caps=caps)
        self.assertEqual((decision["executor"], decision["model"]), ("ollama", "qwen3.5:4b"))

    def test_a_run_cannot_loosen_the_owner_mode(self):
        local = self.local(cost_mode="free-strict")
        self.assertEqual(orchestrate.cost_mode(orchestrate.policy(), local, "existing-subscription")[0], "free-strict")
        self.assertEqual(orchestrate.cost_mode(orchestrate.policy(), local, "local-only")[0], "local-only")
        stricter = self.local(cost_mode="local-only")
        self.assertEqual(self.route("edit-small", local=stricter, mode="existing-subscription")["executor"], "blocked")

    def test_risk_needs_the_owner_and_a_proven_model_not_a_brand(self):
        for mode in (None, "free-strict"):
            yellow = self.route("edit-small", risk="yellow", mode=mode)
            self.assertEqual((yellow["executor"], yellow["review"]), ("blocked", "owner"), mode)
        rows = [{"task": "fix-bug", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 20, "verified": True}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        proven = self.route("edit-small", risk="yellow", mode="free-strict")
        self.assertEqual((proven["executor"], proven["review"]), ("opencode", "owner"))

    def test_large_edits_need_the_large_bench(self):
        rows = [{"task": "fix-bug", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 20, "verified": True}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("edit-large", mode="free-strict")["executor"], "blocked")
        self.assertEqual(self.route("edit-small", files=9, mode="free-strict")["executor"], "blocked")
        rows = [dict(r, task="fix-multi") for r in rows]
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("edit-large", mode="free-strict")["executor"], "opencode")
        self.assertEqual(self.route("edit-small", files=9, mode="free-strict")["executor"], "opencode")

    def test_refactor_needs_the_refactor_module_bench(self):
        rows = [{"task": "fix-multi", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 20, "verified": True}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("refactor", mode="free-strict")["executor"], "blocked")
        rows = [dict(r, task="refactor-module") for r in rows]
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("refactor", mode="free-strict")["executor"], "opencode")

    def test_thirteen_files_need_the_refactor_module_bench(self):
        rows = [{"task": "fix-multi", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 20, "verified": True}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        refused = self.route("edit-small", files=13, mode="free-strict")
        self.assertEqual(refused["executor"], "blocked")
        self.assertIn("13 files is more than", refused["rejected"][0]["why"])
        rows = [dict(r, task="refactor-module") for r in rows]
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("edit-small", files=13, mode="free-strict")["executor"], "opencode")

    def test_nine_files_still_need_fix_multi(self):
        rows = [{"task": "fix-bug", "executor": "opencode", "model": "opencode/glm-5.3-flash-free", "seconds": 20, "verified": True}] * 3
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("edit-small", files=9, mode="free-strict")["executor"], "blocked")
        rows = [dict(r, task="fix-multi") for r in rows]
        orchestrate.bench_file().write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        self.assertEqual(self.route("edit-small", files=9, mode="free-strict")["executor"], "opencode")

    def test_data_use_decides_before_the_name(self):
        both = ("opencode/mimo-v2.6-flash-free", "opencode/longcat-2.5-free")
        self.assertEqual(self.route("edit-small", local=self.local(models=both))["model"], "opencode/longcat-2.5-free")
        private = self.local("personal-private", models=("opencode/mimo-v2.6-flash-free",))
        refused = self.route("edit-small", local=private, mode="free-strict")
        self.assertEqual(refused["executor"], "blocked")
        self.assertIn("may train", refused["rejected"][0]["why"])
        unknown = self.route("edit-small", local=self.local(models=("opencode/jev-1.13-free",)), mode="free-strict")
        self.assertIn("no recorded data policy", unknown["rejected"][0]["why"])
        stranger = self.local(models=("opencode/never-heard-of-it",))
        self.assertEqual(self.route("edit-small", local=stranger, mode="free-strict")["executor"], "blocked")
        stranger["free_models"][0]["data_use"] = "none"
        self.assertEqual(self.route("edit-small", local=stranger, mode="free-strict")["executor"], "opencode")

    def test_the_owner_cannot_soften_what_the_catalog_says(self):
        private = self.local("personal-private", models=("opencode/mimo-v2.6-flash-free",))
        private["free_models"][0]["data_use"] = "none"
        self.assertEqual(self.route("edit-small", local=private, mode="free-strict")["executor"], "blocked")

    def test_paid_unknown_and_expired_offers_are_refused(self):
        today = dt.date.today()
        for change, text in (({"cost": "paid"}, "paid cost"), ({"cost": "unknown"}, "unknown cost"), ({"cost": "trial"}, "trial cost"),
                             ({"review_by": (today - dt.timedelta(days=1)).isoformat()}, "checked again")):
            entry = {"id": "x-free", "executor": "opencode", "cost": "free-promo", "data": {"stores": "no", "trains": "no"}, **change}
            decision = self.route("edit-small", local=self.local(models=("opencode/x-free",)), mode="free-strict",
                                  catalog={"models": [entry]})
            self.assertEqual(decision["executor"], "blocked", change)
            self.assertIn(text, decision["rejected"][0]["why"])

    def test_localhost_is_not_proof_of_local(self):
        conf = orchestrate.policy()
        work = self.local("work")
        self.assertTrue(orchestrate.gate("ollama", "qwen3.5:4b", self.tmp, conf, work, "local-only")[0])
        for model in ("big-model:cloud", "glm-5.3-cloud"):
            self.assertFalse(orchestrate.gate("ollama", model, self.tmp, conf, work)[0], model)
        proxied = {"ollama": {"remote": ["qwen3.5:4b"]}}
        self.assertFalse(orchestrate.gate("ollama", "qwen3.5:4b", self.tmp, conf, work, caps=proxied)[0])
        conf["executors"]["ollama"]["url"] = "http://gateway.example.com:11434"
        self.assertFalse(orchestrate.gate("ollama", "qwen3.5:4b", self.tmp, conf, work)[0])
        self.assertFalse(orchestrate.gate("gateway", "any", self.tmp, orchestrate.policy(), work)[0])

    def test_embedding_and_capabilities(self):
        oconf = dict(orchestrate.policy()["executors"]["ollama"], prefer=["qwen3-embedding:0.6b", "qwen3.5:4b"])
        self.assertEqual(orchestrate.pick_ollama_model(oconf, self.ollama)[0], "qwen3.5:4b")
        nothing = {"models": []}
        self.assertIsNone(orchestrate.pick_ollama_model(oconf, self.ollama, needs=["vision"], catalog=nothing)[0])
        stated = {"models": [{"id": "qwen3.5:4b", "executor": "ollama", "capabilities": ["vision"]}]}
        self.assertEqual(orchestrate.pick_ollama_model(oconf, self.ollama, needs=["vision"], catalog=stated)[0], "qwen3.5:4b")
        seen = dict(self.ollama, capabilities={"qwen3.5:4b": ["completion", "vision"]})
        self.assertEqual(orchestrate.pick_ollama_model(oconf, seen, needs=["vision"])[0], "qwen3.5:4b")
        blocked = orchestrate.delegate_ollama("hello", model="qwen3-embedding:0.6b", caps=self.ollama)
        self.assertEqual(blocked["state"], "blocked")

    def test_split_model_only_with_its_own_history(self):
        oconf = dict(orchestrate.policy()["executors"]["ollama"], prefer=["qwen3.5:9b"])
        info = {"models": ["qwen3.5:9b"], "loaded": [{"name": "qwen3.5:9b", "gpu_share": 0.57}], "remote": []}
        self.assertIsNone(orchestrate.pick_ollama_model(oconf, info)[0])
        measured = {("ollama", "qwen3.5:9b"): {"p50_s": 9.0}}
        self.assertEqual(orchestrate.pick_ollama_model(oconf, info, measured)[0], "qwen3.5:9b")

    def test_delegation_is_gated_too(self):
        repo = self.repo()
        local = self.local(models=("opencode/glm-5.3-flash-free",))
        run = orchestrate.delegate_opencode(repo, "Change a.txt", ["a.txt"], None, model="opencode/glm-5.3-flash-free",
                                            local=local, mode="local-only", command=[sys.executable, "-c", "raise SystemExit(9)"])
        self.assertEqual(run["state"], "blocked")
        unchecked = orchestrate.delegate_opencode(repo, "Change a.txt", ["a.txt"], None, model="opencode/big-pickle", local=local,
                                                  command=[sys.executable, "-c", "raise SystemExit(9)"])
        self.assertEqual(unchecked["state"], "blocked")
        self.assertNotIn("worktree", unchecked)

    def test_a_verified_delegation_records_the_size_of_its_change(self):
        repo = self.repo()
        edit = "import pathlib; pathlib.Path('a.txt').write_text('one\\ntwo\\nthree\\n')"
        run = orchestrate.delegate_opencode(repo, "Change a.txt", ["a.txt"], f'"{sys.executable}" -c "pass"',
                                            model="opencode/glm-5.3-flash-free", local=self.local(), command=[sys.executable, "-c", edit])
        self.assertEqual(run["state"], "verified")
        self.assertEqual(run["size"], {"files": 1, "added": 2, "removed": 0})

    def test_the_gpu_line_keeps_driver_and_power_limit_and_reads_a_missing_one_as_none(self):
        desktop = orchestrate.parse_gpu("NVIDIA GeForce RTX 3090, 24576, 512, 581.42, 250.00")
        self.assertEqual((desktop["driver"], desktop["power_limit_w"], desktop["vram_total_mib"]), ("581.42", 250.0, 24576))
        laptop = orchestrate.parse_gpu("NVIDIA GeForce RTX 2060, 6144, 300, 581.42, [N/A]")
        self.assertEqual((laptop["driver"], laptop["power_limit_w"]), ("581.42", None))
        old = orchestrate.parse_gpu("NVIDIA GeForce RTX 2060, 6144, 300")
        self.assertEqual((old["driver"], old["power_limit_w"]), (None, None))

    def test_table_names_every_task(self):
        conf = orchestrate.policy()
        rows = orchestrate.route_table(self.tmp, local=self.local(), caps=self.caps, mode="free-strict")
        by_task = {row["task"]: row for row in rows}
        self.assertEqual(set(by_task), set(conf["tasks"]) | set(conf["planner_tasks"]))
        self.assertEqual(by_task["plan"]["agent"], "planner")
        self.assertIn("planner work", by_task["plan"]["why"])
        self.assertEqual(by_task["edit-small"]["model"], "opencode/glm-5.3-flash-free")

    def test_no_task_mode_or_class_ever_routes_to_claude(self):
        conf = orchestrate.policy()
        for task in [*conf["tasks"], *conf["planner_tasks"], "no-such-task"]:
            for mode in conf["cost"]["order"]:
                for cls in conf["privacy"]["order"]:
                    decision = self.route(task, local=self.local(cls), caps=self.caps, mode=mode)
                    self.assertNotEqual(decision["executor"], "claude", (task, mode, cls))

    def test_stale_notes_point_to_the_source(self):
        catalog = {"models": [{"id": "old-free", "executor": "opencode", "source": "https://example.com/models", "checked": "2020-01-01"}]}
        local = {"free_models": [{"id": "opencode/old-free", "checked": "2020-01-01"}]}
        notes = " ".join(orchestrate.stale_notes(orchestrate.policy(), catalog, local))
        self.assertIn("https://example.com/models", notes)
        self.assertIn("opencode/old-free", notes)


class WindowsLaunch(Base):
    def test_bare_names_get_their_full_path(self):
        python = Path(sys.executable).name
        self.assertTrue(os.path.isabs(orchestrate.resolve([python, "-V"])[0]))
        self.assertEqual(orchestrate.resolve(["no-such-tool-xyz"]), ["no-such-tool-xyz"])
        self.assertIsNone(orchestrate.run(["no-such-tool-xyz"])["exit"])

    def test_mcp_launch_on_windows(self):
        launch = ["npx", "-y", "pkg@1.0.0"]
        expected = ["cmd", "/c", *launch] if os.name == "nt" else launch
        self.assertEqual(orchestrate.windows_launch(launch), expected)


class OpenCodeMerge(Base):
    def test_merge_keeps_keys_and_is_idempotent(self):
        target = self.tmp / "oc"
        target.mkdir()
        (target / "opencode.jsonc").write_text('{\n  // mine\n  "model": "a/b",\n  "permission": {"bash": "allow"},\n}\n', encoding="utf-8")
        orchestrate.cmd_merge_opencode(target)
        merged = json.loads((target / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(merged["model"], "a/b")
        self.assertEqual(merged["permission"]["bash"]["git push --force*"], "deny")
        self.assertEqual(merged["permission"]["bash"]["*"], "allow")
        backups = list(target.glob("*.bak-*"))
        orchestrate.cmd_merge_opencode(target)
        self.assertEqual(len(list(target.glob("*.bak-*"))), len(backups))


class SafePatch(Base):
    def test_roundtrip(self):
        repo = self.repo()
        git(repo, "checkout", "-q", "-b", "work")
        (repo / "a.txt").write_text("two\n", encoding="utf-8")
        git(repo, "commit", "-q", "-am", "change")
        out = self.tmp / "out.patch"
        code = safe_patch.main(["create", "--repo", str(repo), "--base", "HEAD~1", "--out", str(out),
                                "--test", f'"{sys.executable}" -c "import sys; sys.exit(0)"'])
        self.assertEqual(code, 0)
        self.assertEqual(subprocess.run(["git", "-C", str(repo), "worktree", "list"], capture_output=True,
                                        text=True, check=True).stdout.count("\n"), 1)


class Preserve(Base):
    def test_unchanged_passes_and_snapshot_lives_in_git(self):
        repo = self.repo()
        (repo / "docs").mkdir()
        (repo / "docs" / "preservation.yml").write_text("protect: ['a.txt']\n", encoding="utf-8")
        self.assertEqual(preserve.main(["snapshot", "--repo", str(repo)]), 0)
        self.assertIn(".git", str(preserve.default_baseline(repo)))
        self.assertEqual(preserve.main(["compare", "--repo", str(repo)]), 0)
        (repo / "a.txt").write_text("changed\n", encoding="utf-8")
        self.assertEqual(preserve.main(["compare", "--repo", str(repo)]), 1)


class Memory(Base):
    def test_facts_need_a_reference(self):
        db = memory.connect(self.tmp / "m.db")
        with self.assertRaises(ValueError):
            memory.add(db, "decision", "Use FTS5", source="owner")
        memory.add(db, "decision", "Use FTS5 first", ref="docs/005", source="owner")
        self.assertEqual(len(memory.search(db, "fts5")), 1)

    def test_hints_expire_and_facts_stay(self):
        db = memory.connect(self.tmp / "m.db")
        memory.add(db, "decision", "Keep the scroll scenes", ref="docs/decisions/0003", source="owner")
        hint = memory.add(db, "note", "The router probably prefers GLM")
        db.execute("UPDATE entries SET created = datetime('now', '-200 days')")
        db.commit()
        self.assertEqual({e["source"] for e in memory.export(db)}, {"owner", "agent"})
        self.assertGreater(memory.age_days(memory.export(db)[0]["created"]), memory.OLD_DAYS)
        self.assertEqual(memory.expire(db, 180), 1)
        left = memory.export(db)
        self.assertEqual([e["source"] for e in left], ["owner"])
        self.assertNotIn(hint, [e["id"] for e in left])
        self.assertEqual(memory.search(db, "router"), [])


class Evidence(Base):
    def test_report_matches_schema(self):
        report = evidence.build_report("t", "quick", [evidence.result("a", "c", "PASS")])
        paths = evidence.write_report(report, self.tmp / "r")
        self.assertTrue(paths[1].read_text(encoding="utf-8").startswith("# t: PASS"))
        report["results"][0]["status"] = "OK"
        with self.assertRaises(ValueError):
            evidence.write_report(report, self.tmp / "r2")


class Bench(Base):
    def test_percentiles(self):
        rows = [{"task": "t", "executor": "e", "model": "m", "seconds": s, "verified": True} for s in (10, 20, 30, 40)]
        rows.append({"task": "t", "executor": "e", "model": "m", "seconds": 5, "verified": False})
        summary = orchestrate.summarize_bench(rows)[0]
        self.assertEqual((summary["runs"], summary["pass_rate"], summary["p50_s"]), (5, 0.8, 30))


class Probe(Base):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(session_probe, "recover")
        self.recover = patcher.start()
        self.addCleanup(patcher.stop)

    def test_only_in_standard_repositories(self):
        repo = self.repo()
        self.assertIsNone(session_probe.context(repo))
        (repo / ".standard.yml").write_text("profile: software\n", encoding="utf-8")
        text = session_probe.context(repo)
        self.assertIn("route", text)
        self.assertIn("privacy of this folder", text)

    def test_in_the_standards_own_source(self):
        repo = self.repo()
        (repo / "base").mkdir()
        (repo / "base" / "base.yml").write_text("version: 1.0.0\n", encoding="utf-8")
        (repo / "profiles").mkdir()
        self.assertIn("Executors on this machine", session_probe.context(repo))


class ProbeSupervisor(Base):
    def test_the_supervisor_starts_once_with_the_session_and_can_be_turned_off(self):
        script = ROOT / "scripts" / "orchestrate.py"
        with mock.patch.object(session_probe.subprocess, "Popen") as popen:
            session_probe.recover(script)
            self.assertEqual(Path(popen.call_args.args[0][1]).name, "supervisor.py")
            popen.reset_mock()
            with mock.patch.dict(os.environ, {"STANDARDS_NO_SUPERVISOR": "1"}):
                session_probe.recover(script)
            popen.assert_not_called()


class WebSubprofiles(Base):
    def web_repo(self, **options):
        repo = self.tmp / "site"
        standard.init_repo(repo, {"profile": "web", "name": "site", "options": options, "setup_done": True,
                                  "description": "Test site."})
        return repo

    def test_requests_reach_their_subprofile(self):
        cases = {"Explain how the device is assembled as the reader scrolls": "scroll-storytelling",
                 "Let people change the bandwidth with sliders and see the estimated time": "interactive-data",
                 "An orb that reacts to the microphone signal": "reactive-object",
                 "A portfolio with expressive typography": "editorial",
                 "An exercise with a tutor character that reacts": "characters"}
        for request, expected in cases.items():
            choice = standard.choose_subprofile(request)
            self.assertEqual(choice["subprofile"], expected, request)
            self.assertTrue(choice["summary"])
        self.assertIsNone(standard.choose_subprofile("Make this page more dynamic")["subprofile"])

    def test_the_owner_choice_wins_and_a_named_one_wins_over_it(self):
        repo = self.web_repo(experience="editorial")
        stored = standard.choose_subprofile("Compare two plans with sliders and a chart", repo)
        self.assertEqual((stored["subprofile"], "owner" in stored["why"]), ("editorial", True))
        named = standard.choose_subprofile("Use web/personajes for this exercise", repo)
        self.assertEqual(named["subprofile"], "characters")

    def test_rules_reach_agents_and_old_configs_still_work(self):
        repo = self.web_repo(experience="reactive-object")
        agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("experience = reactive-object", agents)
        self.assertIn("stays still when the pointer moves", agents)
        self.assertLess(len(agents.splitlines()), 150)
        old = standard.resolve(standard.load_profile("web"), {"motion": "subtle", "theme": "both"})
        self.assertEqual(old["problems"], [])
        self.assertFalse([rule for rule in old["option_rules"] if rule.startswith("experience")])

    def test_summaries_fit_a_small_model(self):
        limit = orchestrate.policy()["limits"]["ollama_max_input_chars"]
        specs = bench_tasks.subprofiles()
        self.assertEqual(len(specs), 5)
        self.assertLess(sum(len(spec["summary"]) for spec in specs.values()), limit // 2)
        choices = set(standard.load_profile("web")["options"]["experience"]["choices"])
        self.assertEqual(choices, set(specs) | {"standard"})

    def test_static_design_measures(self):
        sys.path.insert(0, str(ROOT / "skills" / "web-improve" / "scripts"))
        import audit_site
        site = self.tmp / "bad"
        site.mkdir()
        (site / "DESIGN.md").write_text("## Tokens\n\n`--duration-fast: 150ms`\n", encoding="utf-8")
        (site / "index.html").write_text('<html><body><h1>A</h1><h3>B</h3><img src="a.png"></body></html>', encoding="utf-8")
        (site / "site.css").write_text("h1{font-family:Georgia}p{font-family:'Fira Code'}a{font-family:Inter;transition:color 333ms}", encoding="utf-8")
        (site / "orb.js").write_text("function tick(){requestAnimationFrame(tick)}", encoding="utf-8")
        found = {item["check"] for item in audit_site.design_measures(site)["findings"]}
        self.assertEqual(found, {"font-families", "duration-outside-tokens", "script-ignores-reduced-motion", "missing-lang",
                                 "image-without-alt", "image-without-size", "heading-order", "no-reduced-motion-rule"})
        clean = audit_site.design_measures(ROOT / "skills" / "web-improve" / "gallery")
        self.assertEqual(clean["findings"], [])

    def test_motion_libraries_and_the_first_image_are_measured(self):
        sys.path.insert(0, str(ROOT / "skills" / "web-improve" / "scripts"))
        import audit_site
        site = self.tmp / "motion"
        site.mkdir()
        (site / "index.html").write_text('<html lang="en"><body><img src="hero.avif" alt="" width="8" height="4" loading="lazy">'
                                         '<img src="b.avif" alt="" width="8" height="4" loading="lazy"></body></html>', encoding="utf-8")
        (site / "site.css").write_text("@media (prefers-reduced-motion: reduce){*{animation:none}}", encoding="utf-8")
        (site / "scroll.js").write_text("const lenis = new Lenis({ respectReducedMotion: false })\ngsap.to('.card', {y: 10})", encoding="utf-8")
        (site / "safe.js").write_text("const mm = gsap.matchMedia()\nmm.add('(prefers-reduced-motion: no-preference)', () => gsap.to('.a', {x: 1}))\n"
                                      "new Lenis({ anchors: true })", encoding="utf-8")
        found = {(item["check"], item["file"]) for item in audit_site.design_measures(site)["findings"]}
        self.assertEqual(found, {("first-image-lazy", "index.html"), ("gsap-ignores-reduced-motion", "scroll.js"),
                                 ("lenis-ignores-reduced-motion", "scroll.js"), ("lenis-blocks-anchors", "scroll.js")})


class OllamaOptions(unittest.TestCase):
    def setUp(self):
        self.conf = orchestrate.policy()
        self.conf["executors"]["ollama"].update(temperature=0, seed=42, full_gpu_margin_mib=1536)

    def test_a_model_that_fits_goes_whole_on_the_card(self):
        options = orchestrate.ollama_options("qwen2.5:7b", "classify", self.conf, {"vram_total_mib": 6144}, 4683073952)
        self.assertEqual((options["temperature"], options["seed"], options["num_gpu"]), (0, 42, 999))

    def test_a_model_that_does_not_fit_is_split_by_ollama(self):
        options = orchestrate.ollama_options("qwen3.5:9b", "classify", self.conf, {"vram_total_mib": 6144}, 6550825550)
        self.assertNotIn("num_gpu", options)

    def test_no_margin_and_no_card_leave_the_split_to_ollama(self):
        self.assertNotIn("num_gpu", orchestrate.ollama_options("qwen2.5:7b", "classify", self.conf, None, 4683073952))
        self.conf["executors"]["ollama"]["full_gpu_margin_mib"] = None
        self.assertNotIn("num_gpu", orchestrate.ollama_options("qwen2.5:7b", "classify", self.conf, {"vram_total_mib": 6144}, 4683073952))

    def test_distilled_motion_and_perf_hotpath_references_stay_compact(self):
        motion_skill = ROOT / "skills" / "motion-create" / "SKILL.md"
        self.assertTrue(motion_skill.is_file())
        self.assertLessEqual(len(motion_skill.read_text(encoding="utf-8").splitlines()), 130)
        self.assertTrue((ROOT / "skills" / "repo-improve" / "references" / "perf-hotpath-rust.md").is_file())


if __name__ == "__main__":
    unittest.main()
