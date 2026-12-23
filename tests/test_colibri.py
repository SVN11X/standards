"""Colibri as a local provider: discovery, channel, routing without silent substitution, the ecosystem doctor."""
import datetime as dt
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402
import bench_tasks  # noqa: E402
import colibri  # noqa: E402
import ecosystem  # noqa: E402
import orchestrate  # noqa: E402


class Models(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"data": [{"id": "fake-coder"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def serve():
    server = http.server.HTTPServer(("127.0.0.1", 0), Models)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class ColibriTests(unittest.TestCase):
    def test_detect_reads_model_ids(self):
        server = serve()
        try:
            info = orchestrate.detect_colibri({"url": f"http://127.0.0.1:{server.server_port}"})
        finally:
            server.shutdown()
            server.server_close()
        self.assertTrue(info["up"])
        self.assertEqual(info["models"], ["fake-coder"])

    def test_detect_reports_a_stopped_server(self):
        info = orchestrate.detect_colibri({"url": "http://127.0.0.1:9"}, timeout=0.5)
        self.assertFalse(info["up"])
        self.assertIn("error", info)

    def test_loopback_colibri_is_local_and_a_remote_one_is_not(self):
        conf = orchestrate.policy()
        self.assertEqual(orchestrate.channel("opencode", "colibri/fake-coder", conf), "local")
        conf["executors"]["colibri"]["url"] = "http://example.com:8000"
        self.assertEqual(orchestrate.channel("colibri", "fake-coder", conf), "remote_free")

    def test_stopped_colibri_is_refused_and_never_replaced(self):
        conf, caps = orchestrate.policy(), {"opencode": {"path": "opencode"}, "colibri": {"up": False, "models": []}}
        ok, why, model = orchestrate.eligible("colibri", "edit-small", ROOT, 0, conf, {}, caps)
        self.assertFalse(ok)
        self.assertIsNone(model)
        self.assertIn("not running", why)

    def test_running_colibri_needs_proof_where_the_policy_asks_for_it(self):
        conf, local = orchestrate.policy(), {}
        caps = {"opencode": {"path": "opencode"}, "colibri": {"up": True, "models": ["fake-coder"]}}
        ok, _, model = orchestrate.eligible("colibri", "edit-small", ROOT, 0, conf, local, caps, {}, None, False, {})
        self.assertTrue(ok)
        self.assertEqual(model, "colibri/fake-coder")
        ok, why, _ = orchestrate.eligible("colibri", "edit-large", ROOT, 0, conf, local, caps, {}, None, True, {})
        self.assertFalse(ok)
        self.assertIn("bench class", why)

    def test_ecosystem_spec_keeps_the_four_owner_models(self):
        keep = ecosystem.spec()["ollama"]["keep"]
        self.assertEqual(sorted(keep), sorted(["qwen3.5:4b", "qwen3.5:9b", "qwen2.5:7b", "qwen3-embedding:0.6b"]))
        self.assertFalse(set(keep) & set(ecosystem.spec()["ollama"]["install"]))

    def test_register_refuses_when_colibri_is_down(self):
        original = colibri.probe
        colibri.probe = lambda conf=None: {"up": False, "models": []}
        try:
            self.assertFalse(colibri.register(ROOT / "nonexistent")["ok"])
        finally:
            colibri.probe = original


class OnDemandTests(unittest.TestCase):
    """Auto start and idle stop. Nothing here starts, stops or spawns anything real."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        (self.home / "clone" / "c").mkdir(parents=True)
        (self.home / "clone" / "c" / "coli").write_text("", encoding="utf-8")
        self.patch(mock.patch.dict(os.environ, {"STANDARDS_HOME": self.tmp.name}))
        self.conf = orchestrate.policy()
        self.cconf = self.conf["executors"]["colibri"]
        self.cconf.update(home=str(self.home / "clone"), auto_start=True, idle_stop_min=15, min_free_ram_gb=20)
        self.up, self.server = False, {"state": "stopped", "pid": None}
        self.probe = self.patch(mock.patch.object(colibri, "probe", side_effect=self.answer))
        self.patch(mock.patch.object(colibri, "server_status", side_effect=lambda: {"server": dict(self.server)}))
        self.ensure = self.patch(mock.patch.object(colibri, "ensure", side_effect=self.started))
        self.stop = self.patch(mock.patch.object(colibri, "stop", return_value={"exit": 0}))
        self.spawn = self.patch(mock.patch.object(colibri, "spawn_watcher"))
        self.alive = self.patch(mock.patch.object(colibri, "alive", return_value=True))
        self.free = self.patch(mock.patch.object(orchestrate, "free_memory_bytes", return_value=64 * 1024 ** 3))

    def patch(self, patcher):
        value = patcher.start()
        self.addCleanup(patcher.stop)
        return value

    def answer(self, conf=None):
        return {"up": self.up, "models": ["fake-coder"] if self.up else [], "url": "x"}

    def started(self, **kwargs):
        self.up, self.server = True, {"state": "ready", "pid": 41}
        return {"ok": True, **self.answer()}

    def data(self):
        return json.loads(colibri.state_path().read_text(encoding="utf-8"))

    def route(self, models, model=None):
        caps = {"opencode": {"path": "opencode", "models": models}, "colibri": {"up": False, "models": []}}
        return orchestrate.eligible("colibri", "edit-small", ROOT, 0, self.conf, {}, caps, {}, None, False, {}, model=model)

    def test_route_offers_a_stopped_server_that_starts_on_demand(self):
        ok, why, model = self.route(["opencode/a-free", "colibri/fake-coder"])
        self.assertEqual((ok, model), (True, "colibri/fake-coder"))
        self.assertIn("starts on demand", why)
        self.assertIn("lists colibri/fake-coder", self.route(["colibri/fake-coder"], "colibri/other")[1])

    def test_route_keeps_the_old_message_when_anything_is_missing(self):
        for change, models in (({"auto_start": False}, ["colibri/fake-coder"]), ({}, ["opencode/a-free"]),
                               ({"home": str(self.home / "none")}, ["colibri/fake-coder"])):
            saved = dict(self.cconf)
            self.cconf.update(change)
            ok, why, _ = self.route(models)
            self.assertEqual((ok, why), (False, "Colibri is not running (python scripts/colibri.py ensure)"))
            self.cconf.update(saved)

    def test_a_stopped_server_is_started_and_recorded_as_owned(self):
        info, problem = colibri.autostart(self.cconf)
        self.assertEqual((problem, info["models"]), (None, ["fake-coder"]))
        self.assertEqual(self.data()["owned"]["pid"], 41)
        self.spawn.assert_called_once()
        colibri.autostart(self.cconf)
        self.ensure.assert_called_once()
        self.assertFalse((self.home / "colibri-start.lock").exists())

    def test_too_little_free_ram_blocks_the_start(self):
        self.free.return_value = 8 * 1024 ** 3
        _, problem = colibri.autostart(self.cconf)
        self.assertIn("8.0 GB of RAM are free and the start needs 20 GB", problem)
        self.free.return_value = None
        self.assertIn("cannot be read", colibri.autostart(self.cconf)[1])
        self.ensure.assert_not_called()

    def test_a_server_someone_else_is_loading_is_never_owned_or_restarted(self):
        self.server = {"state": "loading", "pid": 7}
        colibri.autostart(self.cconf)
        self.assertEqual(self.ensure.call_args.kwargs["restarts"], 0)
        self.assertFalse(colibri.state_path().exists())
        self.free.assert_not_called()

    def test_a_start_lock_of_a_dead_or_old_holder_is_taken_over(self):
        path = self.home / "lock"
        path.write_text("999999", encoding="utf-8")
        self.assertFalse(colibri.acquire(path, 60))
        self.alive.return_value = False
        self.assertTrue(colibri.acquire(path, 60))
        self.alive.return_value = True
        os.utime(path, (time.time() - 120, time.time() - 120))
        self.assertTrue(colibri.acquire(path, 60))

    def owned(self, idle_s=3600, pid=41, uses=None):
        self.server = {"state": "ready", "pid": 41}
        return {"owned": {"pid": pid}, "last_use": time.time() - idle_s, "uses": uses or {}}

    def test_idle_stop_stops_only_an_idle_owned_server(self):
        self.assertIsNone(colibri.idle_check(self.cconf, {}))
        self.assertGreater(colibri.idle_check(self.cconf, self.owned(idle_s=60)), 0)
        self.stop.assert_not_called()
        data = self.owned()
        self.assertIsNone(colibri.idle_check(self.cconf, data))
        self.stop.assert_called_once()
        self.assertNotIn("owned", data)

    def test_a_server_restarted_by_hand_is_not_stopped(self):
        data = self.owned(pid=12)
        self.assertIsNone(colibri.idle_check(self.cconf, data))
        self.stop.assert_not_called()
        self.assertNotIn("owned", data)

    def test_a_running_delegation_holds_the_server_and_a_dead_one_does_not(self):
        use = {"t": {"pid": 5, "at": time.time()}}
        self.assertEqual(colibri.idle_check(self.cconf, self.owned(uses=use)), colibri.POLL_S)
        self.stop.assert_not_called()
        self.alive.return_value = False
        self.assertIsNone(colibri.idle_check(self.cconf, self.owned(uses=use)))
        self.stop.assert_called_once()

    def test_use_is_marked_while_it_runs_and_refreshed_at_the_end(self):
        with colibri.in_use():
            self.assertEqual(len(self.data()["uses"]), 1)
        self.assertEqual(self.data()["uses"], {})
        self.assertIn("last_use", self.data())
        self.spawn.assert_not_called()

    def test_only_one_watcher_runs(self):
        colibri.watcher_lock().write_text(str(os.getpid()), encoding="utf-8")
        self.assertIn("another", colibri.idle_stop()["note"])
        colibri.watcher_lock().unlink()
        self.assertIn("nothing left", colibri.idle_stop()["note"])
        self.assertFalse(colibri.watcher_lock().exists())

    def delegate(self):
        repo = orchestrate.make_bench_repo(self.home / "repo")
        local = {"folders": [{"path": str(self.home), "class": "personal-public"}]}
        with mock.patch.object(orchestrate, "detect_colibri", return_value={"up": False, "models": []}):
            return orchestrate.delegate_opencode(repo, "task", ["*"], None, model="colibri/other", conf=self.conf,
                                                 local=local, executor="colibri")

    def test_delegate_starts_a_stopped_server_and_never_takes_another_model(self):
        run = self.delegate()
        self.ensure.assert_called_once()
        self.assertEqual(run["state"], "blocked")
        self.assertIn("serves colibri/fake-coder, not colibri/other", run["history"][-1]["note"])
        self.assertEqual(self.data()["uses"], {})

    def test_delegate_blocks_when_the_start_fails(self):
        self.ensure.side_effect = lambda **kwargs: {"ok": False, "error": "Colibri did not answer"}
        note = self.delegate()["history"][-1]["note"]
        self.assertIn("Colibri is not running", note)
        self.assertIn("did not answer. No other model was used", note)


class McpRegistrationTests(unittest.TestCase):
    def test_mcp_entry_denies_the_tools_that_change_the_machine_and_keeps_other_keys(self):
        data = {"tools": {"webfetch": False}, "mcp": {"other": {"type": "remote", "url": "https://example.test"}}}
        colibri.apply_mcp(data, {"home": "C:/colibri"})
        entry = data["mcp"]["colibri"]
        self.assertEqual((entry["type"], entry["command"][-1], entry["enabled"]), ("local", "mcp", True))
        self.assertTrue(entry["command"][-2].replace("\\", "/").endswith("c/coli"))
        self.assertIn("other", data["mcp"])
        self.assertEqual({k: v for k, v in data["tools"].items() if v is False},
                         {"webfetch": False, "colibri_install": False, "colibri_start": False, "colibri_stop": False})
        self.assertTrue(all(name.startswith("colibri_") for name in colibri.DENIED_MCP_TOOLS))


class AnalyzerAndPinTests(unittest.TestCase):
    """Colibri in the analyzer coverage, and a request that pins Colibri: the model served, its evidence and the block reason."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.environ.get("STANDARDS_HOME")
        os.environ["STANDARDS_HOME"] = self.tmp.name
        self.addCleanup(lambda: os.environ.__setitem__("STANDARDS_HOME", old) if old else os.environ.pop("STANDARDS_HOME", None))
        self.real_load = orchestrate.providers.load
        orchestrate.providers.load = lambda path=None: {}
        self.addCleanup(setattr, orchestrate.providers, "load", self.real_load)
        self.conf = orchestrate.policy()
        self.caps = {"opencode": {"path": "opencode", "models": []}, "colibri": {"up": True, "models": ["fake-coder"], "url": "x"},
                     "ollama": {"up": False}}

    def history(self, model, verified, n, timeout=False, task="fix-bug"):
        rows = [{"task": task, "executor": "colibri", "model": model, "seconds": 600, "verified": verified, "timeout": timeout,
                 "date": dt.datetime.now(dt.timezone.utc).isoformat(), "grader": bench_tasks.grader_version(task)}] * n
        with orchestrate.bench_file().open("a", encoding="utf-8") as handle:
            handle.write("".join(json.dumps(row) + "\n" for row in rows))

    def colibri_records(self, caps, local=None, local_agents=False):
        found = analyze.coverage(self.conf, local or {}, caps, {}, "local-only", local_agents)
        return {r["model"]: r for r in found if analyze.route_key(r)[0] == "colibri"}

    def test_a_served_model_is_eligible_as_a_coding_agent_only_with_local_agents(self):
        record = self.colibri_records(self.caps)["colibri/fake-coder"]
        self.assertEqual((record["status"], record["tasks"]), ("eligible", []))
        self.assertIn("--local-agents", record["cannot"][0])
        record = self.colibri_records(self.caps, local_agents=True)["colibri/fake-coder"]
        self.assertEqual(record["tasks"], list(bench_tasks.AGENT_TASKS))
        steps, _ = analyze.build_plan([record], self.conf, runs=1, tasks=["fix-bug"])
        self.assertEqual([(s["executor"], s["model"], s["task"]) for s in steps if s["executor"] != "tools"],
                         [("colibri", "colibri/fake-coder", "fix-bug")])

    def test_a_stopped_colibri_is_unavailable_and_keeps_the_history_of_its_id(self):
        self.history("colibri/qwen3-coder-30b", False, 1, timeout=True)
        caps = {**self.caps, "colibri": {"up": False, "models": []}}
        record = self.colibri_records(caps)["colibri/qwen3-coder-30b"]
        self.assertEqual(record["status"], "unavailable")
        self.assertIn("fix-bug: 0 of 1 runs accepted (3 needed), 1 timed out", record["evidence"])
        self.assertEqual(record["fix"], "python scripts/colibri.py ensure")

    def test_another_served_id_keeps_its_own_evidence(self):
        self.history("colibri/old-coder", True, 3)
        records = self.colibri_records(self.caps)
        self.assertEqual(records["colibri/old-coder"]["status"], "not-served")
        self.assertIn("3 of 3", records["colibri/old-coder"]["evidence"])
        self.assertEqual(records["colibri/fake-coder"]["evidence"], "no bench run yet")

    def test_an_opencode_alias_of_the_colibri_model_is_counted_once(self):
        today = dt.date.today().isoformat()
        found = analyze.coverage(self.conf, {"free_models": [{"id": "colibri/fake-coder", "checked": today}]}, self.caps, {}, "local-only")
        same = [r for r in found if r["model"] == "colibri/fake-coder"]
        self.assertEqual([r["executor"] for r in same], ["colibri"])

    def route(self, task="edit-small", caps=None, model=None):
        return orchestrate.route(task, ROOT, conf=self.conf, local={}, caps=caps or self.caps, mode="local-only", catalog={},
                                 cool={}, pin="colibri", model=model)

    def test_a_pinned_colibri_names_the_model_and_its_evidence(self):
        self.history("colibri/fake-coder", False, 1, timeout=True)
        decision = self.route()
        self.assertEqual((decision["executor"], decision["model"], decision["fallbacks"]), ("colibri", "colibri/fake-coder", []))
        self.assertIn("fix-bug: 0 of 1 runs accepted (3 needed), 1 timed out", decision["reasons"][-1])

    def test_a_pinned_colibri_is_blocked_with_the_reason_and_never_replaced(self):
        down = self.route(caps={**self.caps, "colibri": {"up": False, "models": []}})
        self.assertEqual((down["executor"], down["fallbacks"]), ("blocked", []))
        self.assertIn("Colibri is not running", down["rejected"][0]["why"])
        other = self.route(model="other-coder")
        self.assertEqual(other["executor"], "blocked")
        self.assertIn("serves colibri/fake-coder, not colibri/other-coder", other["rejected"][0]["why"])
        self.history("colibri/fake-coder", False, 2, timeout=True)
        failed = self.route()
        self.assertEqual(failed["executor"], "blocked")
        self.assertIn("failed the bench class", failed["rejected"][0]["why"])
        unlisted = self.route(task="classify")
        self.assertEqual(unlisted["executor"], "blocked")
        self.assertIn("does not list colibri for classify", unlisted["reasons"][0])

    def test_counters_nobody_reported_read_n_a(self):
        text = orchestrate.usage_text({"model": "colibri/fake-coder", "input_chars": 900, "seconds": 12.5})
        self.assertEqual(text, "model colibri/fake-coder, input n/a tokens (900 characters), output n/a tokens, 12.5 s")

    def test_the_night_run_does_not_repeat_a_failure_with_nothing_changed(self):
        self.history("colibri/fake-coder", False, 2, timeout=True)
        record = self.colibri_records(self.caps, local_agents=True)["colibri/fake-coder"]
        steps, cut = analyze.build_plan([record], self.conf, tasks=["fix-bug"])
        self.assertFalse([s for s in steps if s["executor"] == "colibri"])
        self.assertEqual(cut[0]["status"], "failed-before")
        again, _ = analyze.build_plan([record], self.conf, runs=1, tasks=["fix-bug"])
        self.assertTrue([s for s in again if s["executor"] == "colibri"])

    def test_two_fresh_passes_get_only_the_missing_run(self):
        self.history("colibri/fake-coder", True, 2)
        record = self.colibri_records(self.caps, local_agents=True)["colibri/fake-coder"]
        steps, _ = analyze.build_plan([record], self.conf, tasks=["fix-bug"])
        self.assertEqual([s["run"] for s in steps if s["executor"] == "colibri"], [3])

    def test_an_edit_task_counts_as_authorized_through_its_bench_class(self):
        found = [{"executor": "colibri", "model": "colibri/fake-coder", "status": "eligible", "tasks": ["fix-bug"]}]
        table = {r["task"]: r for r in orchestrate.model_states(found, self.conf)}
        self.assertEqual(table["edit-small"]["authorized"], "yes")


if __name__ == "__main__":
    unittest.main()
