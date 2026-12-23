"""Tests for the native Antigravity plugin bundle, hooks adapter, router client, and ToS boundaries."""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "hooks"))
sys.path.insert(0, str(ROOT / "tests"))

import analyze  # noqa: E402
import antigravity_hook  # noqa: E402
import handoff  # noqa: E402
import orchestrate  # noqa: E402
import peerbox  # noqa: E402
import route_prompt  # noqa: E402
import router  # noqa: E402
import session_probe  # noqa: E402
import shift_notice  # noqa: E402
import standard  # noqa: E402
import workplan  # noqa: E402
from test_fingerprint import WEB, repo  # noqa: E402


EXPECTED_ANTIGRAVITY_MODELS = {
    "gemini-pro-orchestrator-neon",
    "gemini-pro-orchestrator-g1-pro",
    "gemini-4-neon-xhigh",
    "gemini-4-neon-high",
    "gemini-4-neon-medium",
    "gemini-4-neon-low",
    "gemini-4-argon-high",
    "gemini-4-argon-medium",
    "gemini-4-argon-low",
    "gemini-4-hydrogen-xhigh",
    "gemini-4-hydrogen-high",
    "gemini-4-hydrogen-medium",
    "gemini-4-hydrogen-low",
    "gemini-3.8-flash-high",
    "gemini-3.8-flash-medium",
    "gemini-3.8-flash-low",
    "claude-opus-5-5-high",
    "claude-opus-5-5-medium",
    "claude-opus-5-5-low",
    "claude-sonnet-5-5-high",
    "claude-sonnet-5-5-medium",
    "claude-sonnet-5-5-low",
    "gpt-oss-120b-medium",
}


class PluginGenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "standards-antigravity"
        standard.cmd_antigravity_plugin(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_generates_complete_bundle(self):
        for rel in ("plugin.json", "hooks.json", "README.md", "LICENSE"):
            self.assertTrue((self.out / rel).is_file(), rel)
        skills = standard.skill_names()
        self.assertEqual(len(skills), 14)
        self.assertIn("motion-create", skills)
        self.assertIn("gcp-tutor", skills)
        self.assertIn("audit-before-install", skills)
        self.assertFalse((ROOT / "skills" / "assigned-tasks").exists())
        for name in skills:
            self.assertTrue((self.out / "skills" / name / "SKILL.md").is_file(), name)
        self.assertTrue((self.out / "skills" / "assigned-tasks" / "SKILL.md").is_file())
        manifest = json.loads((self.out / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn("15 skills", manifest["description"])
        self.assertIn("Continue with the tasks assigned by Claude Code", manifest["suggestedPrompts"])
        self.assertTrue((self.out / "skills" / "repo-setup" / "standard" / "VERSION").is_file())
        self.assertTrue((self.out / "skills" / "repo-setup" / "standard" / "scripts" / "router.py").is_file())
        self.assertTrue((self.out / "skills" / "repo-setup" / "standard" / "scripts" / "handoff.py").is_file())
        self.assertTrue((self.out / "skills" / "code-review" / "references" / "patterns" / "index.md").is_file())
        for mod in standard.ANTIGRAVITY_HOOK_MODULES:
            self.assertTrue((self.out / "hooks" / mod).is_file(), mod)

    def test_plugin_json_strict_schema(self):
        manifest = json.loads((self.out / "plugin.json").read_text(encoding="utf-8"))
        allowed = {
            "name", "displayName", "version", "description", "suggestedPrompts",
            "author", "homepage", "repository", "license", "keywords",
        }
        self.assertEqual(set(manifest), allowed)
        self.assertRegex(manifest["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertIsInstance(manifest["suggestedPrompts"], list)
        self.assertTrue(1 <= len(manifest["suggestedPrompts"]) <= 3)
        self.assertTrue(all(isinstance(p, str) and p.strip() for p in manifest["suggestedPrompts"]))
        self.assertTrue(manifest["homepage"].startswith("https://"))
        self.assertTrue(manifest["repository"].startswith("https://"))
        self.assertIsInstance(manifest["author"], dict)
        self.assertTrue(manifest["author"]["name"])
        self.assertTrue(manifest["author"]["url"].startswith("https://"))
        self.assertEqual(manifest["license"], "MIT")
        self.assertIsInstance(manifest["keywords"], list)
        self.assertTrue(all(isinstance(k, str) and k for k in manifest["keywords"]))

    def test_hooks_json_strict_structure(self):
        hooks_cfg = json.loads((self.out / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("standards", hooks_cfg)
        spec = hooks_cfg["standards"]
        self.assertEqual(set(spec), {"SessionStart", "PreToolUse", "PostToolUse", "PreInvocation", "Stop"})
        for flat_event in ("SessionStart", "PreInvocation", "Stop"):
            handlers = spec[flat_event]
            self.assertIsInstance(handlers, list)
            self.assertTrue(handlers)
            for handler in handlers:
                self.assertEqual(handler["type"], "command")
                self.assertTrue(handler["command"].startswith("python hooks/antigravity_hook.py "))
                self.assertNotIn("CLAUDE_PLUGIN_ROOT", handler["command"])
                self.assertGreater(handler["timeout"], 0)
        for grouped_event in ("PreToolUse", "PostToolUse"):
            groups = spec[grouped_event]
            self.assertIsInstance(groups, list)
            self.assertTrue(groups)
            for group in groups:
                self.assertTrue(group.get("matcher"))
                self.assertTrue(group.get("hooks"))
                for handler in group["hooks"]:
                    self.assertEqual(handler["type"], "command")
                    self.assertTrue(handler["command"].startswith("python hooks/antigravity_hook.py "))
                    self.assertGreater(handler["timeout"], 0)

    def test_agents_frontmatter_tiers_and_exact_tools(self):
        expected_tiers = {
            "repo-scout": "flash",
            "standard-runner": "flash",
            "delegate-runner": "flash",
            "item-worker": "pro",
            "ci-fixer": "pro",
            "content-auditor": "pro",
            "web-tester": "pro",
            "desktop-tester": "pro",
            "deep-reviewer": "inherit",
        }
        cards = sorted((self.out / "agents").glob("*.md"))
        self.assertEqual({c.stem for c in cards}, set(expected_tiers))
        for card in cards:
            text = card.read_text(encoding="utf-8")
            parts = text.split("---", 2)
            self.assertGreaterEqual(len(parts), 3, card.name)
            meta = yaml.safe_load(parts[1])
            self.assertEqual(set(meta), {"name", "description", "model", "subagent", "mainAgent", "commandExecutionPolicy", "tools"})
            self.assertEqual(meta["name"], card.stem)
            self.assertEqual(meta["model"], expected_tiers[card.stem], card.name)
            self.assertIn(meta["model"], {"inherit", "flash_lite", "flash", "pro"})
            self.assertIs(meta["subagent"], True)
            self.assertIs(meta["mainAgent"], False)
            tools = meta["tools"]
            self.assertIsInstance(tools, list)
            self.assertIn("send_message", tools)
            self.assertFalse(set(tools) - standard.ANTIGRAVITY_ALLOWED_TOOLS, (card.name, tools))
            expected_policy = "sandbox" if "run_command" in tools else "off"
            self.assertEqual(meta["commandExecutionPolicy"], expected_policy)
        delegate_text = (self.out / "agents" / "delegate-runner.md").read_text(encoding="utf-8")
        self.assertIn("Never delegate to agy", delegate_text)
        self.assertNotIn("so Claude does not", delegate_text)

    def test_claude_code_bundle_stays_intact(self):
        skills_out = Path(self.tmp.name) / "skills-repo"
        standard.cmd_skills_repo(skills_out)
        self.assertTrue((skills_out / "repo" / ".claude-plugin" / "plugin.json").is_file())
        self.assertTrue((skills_out / "repo" / "hooks" / "hooks.json").is_file())
        self.assertFalse((skills_out / "repo" / "hooks" / "antigravity_hook.py").exists())
        source_scout = (ROOT / "agents" / "repo-scout.md").read_text(encoding="utf-8")
        self.assertIn("model: haiku", source_scout)


class HookAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.home = self.root / "home"
        self.old_env = {
            k: os.environ.get(k)
            for k in ("STANDARDS_HOME", "STANDARDS_NO_SUPERVISOR", "STANDARDS_SHIFT_NOTICE", "PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOT", "STANDARD_PY")
        }
        os.environ["STANDARDS_HOME"] = str(self.home)
        os.environ["STANDARDS_NO_SUPERVISOR"] = "1"
        os.environ.pop("STANDARDS_SHIFT_NOTICE", None)
        self.repo = self.root / "sample"
        standard.init_repo(self.repo, {"profile": "software", "name": "sample", "setup_done": True, "description": "Sample repo."})
        standard.git_add_all(self.repo)

    def tearDown(self):
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_session_start_injects_probe_and_style(self):
        out = antigravity_hook.dispatch("session-start", {"conversationId": "conv-1", "workspacePaths": [str(self.repo)]})
        steps = out.get("injectSteps") or []
        self.assertEqual(len(steps), 1)
        msg = steps[0]["systemMessage"]["systemMessage"]
        self.assertIn("Executors on this machine:", msg)
        self.assertIn("Direct answer style", msg)

    def test_pre_tool_run_command_decisions(self):
        allow = antigravity_hook.dispatch("pre-tool", {
            "cwd": str(self.repo),
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}},
        })
        self.assertEqual(allow, {"decision": "allow"})

        ask = antigravity_hook.dispatch("pre-tool", {
            "cwd": str(self.repo),
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin main"}},
        })
        self.assertEqual(ask["decision"], "force_ask")
        self.assertIn("force push", ask["reason"])

        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "local.yml").write_text("autopilot:\n  merge: when-green\n", encoding="utf-8")
        merge_deny = antigravity_hook.dispatch("pre-tool", {
            "cwd": str(self.repo),
            "toolCall": {"name": "run_command", "args": {"CommandLine": "gh pr merge 5"}},
        })
        self.assertEqual(merge_deny["decision"], "deny")
        self.assertIn("merge_when_green.py", merge_deny["reason"])

        os.environ["STANDARD_PY"] = str(ROOT / "scripts" / "standard.py")
        (self.repo / "loose_root_file.py").write_text("x = 1\n", encoding="utf-8")
        commit_deny = antigravity_hook.dispatch("pre-tool", {
            "cwd": str(self.repo),
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git add -A && git commit -m 'feat: bad'"}},
        })
        self.assertEqual(commit_deny["decision"], "deny")
        self.assertIn("standard check fails", commit_deny["reason"])

    def test_pre_tool_secret_scan_blocks_before_write(self):
        groq_key = "gsk_" + "A" * 44
        aws_key = "AKIA" + "1234567890ABCDEF"
        anthropic_key = "sk-ant-" + "B" * 24

        cases = [
            ("write_to_file", {"TargetFile": str(self.repo / "src" / "a.py"), "CodeContent": f'KEY = "{groq_key}"\n'}),
            ("replace_file_content", {"TargetFile": str(self.repo / "src" / "a.py"), "ReplacementContent": f'AWS = "{aws_key}"\n'}),
            ("multi_replace_file_content", {
                "TargetFile": str(self.repo / "src" / "a.py"),
                "ReplacementChunks": [{"ReplacementContent": "clean"}, {"ReplacementContent": f'K = "{anthropic_key}"'}],
            }),
            ("write_file", {"Path": str(self.repo / "src" / "a.py"), "Content": f'KEY = "{groq_key}"\n'}),
            ("edit_file", {"Path": str(self.repo / "src" / "a.py"), "Replacement": f'KEY = "{aws_key}"\n'}),
        ]
        for tool_name, args in cases:
            with self.subTest(tool_name):
                res = antigravity_hook.dispatch("pre-tool", {"cwd": str(self.repo), "toolCall": {"name": tool_name, "args": args}})
                self.assertEqual(res["decision"], "deny")
                self.assertIn("Remove it before writing", res["reason"])

        clean = antigravity_hook.dispatch("pre-tool", {
            "cwd": str(self.repo),
            "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(self.repo / "src" / "ok.py"), "CodeContent": "x = 1\n"}},
        })
        self.assertEqual(clean, {"decision": "allow"})

        example = antigravity_hook.dispatch("pre-tool", {
            "cwd": str(self.repo),
            "toolCall": {"name": "write_to_file", "args": {"TargetFile": str(self.repo / ".env.example"), "CodeContent": f"KEY={groq_key}\n"}},
        })
        self.assertEqual(example, {"decision": "allow"})

    def test_post_tool_and_pre_invocation_shift_notice_and_claude_coexistence(self):
        target = self.repo / "src" / "app.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x = 1\n", encoding="utf-8")

        res_read = antigravity_hook.dispatch("post-tool", {
            "conversationId": "ag-sess-1",
            "cwd": str(self.repo),
            "toolCall": {"name": "view_file", "args": {"AbsolutePath": str(target)}},
        })
        self.assertEqual(res_read, {})

        time.sleep(0.03)
        shift_notice.handle({"session_id": "claude-sess-9", "cwd": str(self.repo), "tool_name": "Edit", "tool_input": {"file_path": str(target)}})

        inv1 = antigravity_hook.dispatch("pre-invocation", {
            "conversationId": "ag-sess-1",
            "cwd": str(self.repo),
            "lastUserInput": "",
        })
        msg = inv1["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("changed under you: session claude-s", msg)

        inv2 = antigravity_hook.dispatch("pre-invocation", {
            "conversationId": "ag-sess-1",
            "cwd": str(self.repo),
            "lastUserInput": "",
        })
        self.assertEqual(inv2, {})

        # Antigravity edits a file and Claude Code gets notified through the same shift.db.
        other = self.repo / "src" / "shared.py"
        other.write_text("y = 1\n", encoding="utf-8")
        shift_notice.handle({"session_id": "claude-sess-9", "cwd": str(self.repo), "tool_name": "Read", "tool_input": {"file_path": str(other)}})
        time.sleep(0.03)
        antigravity_hook.dispatch("post-tool", {
            "conversationId": "ag-sess-1",
            "cwd": str(self.repo),
            "toolCall": {"name": "replace_file_content", "args": {"TargetFile": str(other)}},
        })
        claude_notice = shift_notice.handle({
            "session_id": "claude-sess-9",
            "cwd": str(self.repo),
            "tool_name": "Read",
            "tool_input": {"file_path": str(self.repo / "README.md")},
        })
        self.assertIsNotNone(claude_notice)
        self.assertIn("antigrav", claude_notice["hookSpecificOutput"]["additionalContext"])

    def test_pre_invocation_routes_once_per_changed_prompt_and_registers_peerbox(self):
        web_repo = repo(self.root / "very-long-repository-name-for-peerbox-limit-check", WEB)
        payload = {
            "conversationId": "abc12345-6789",
            "cwd": str(web_repo),
            "lastUserInput": "Mejora el diseño de la página",
        }
        first = antigravity_hook.dispatch("pre-invocation", payload)
        msg = first["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("work request", msg)
        self.assertIn("item-worker subagents with workspace share", msg)
        self.assertIn("/swarm", msg)
        self.assertNotIn("plan_autopilot.py", msg)

        # Same lastUserInput on subsequent model invocation in same turn does not re-route.
        second = antigravity_hook.dispatch("pre-invocation", payload)
        self.assertEqual(second, {})

        # Peerbox registered with antigravity- prefix within NAME_RULE bounds.
        with contextlib.closing(peerbox.connect()) as db:
            peers = [dict(r) for r in db.execute("select * from peers").fetchall()]
        self.assertEqual(len(peers), 1)
        self.assertTrue(peers[0]["name"].startswith("antigravity-"))
        self.assertRegex(peers[0]["name"], peerbox.NAME_RULE)
        self.assertEqual(peers[0]["client"], "antigravity")

        # Question stays silent.
        question = antigravity_hook.dispatch("pre-invocation", {
            "conversationId": "abc12345-6789",
            "cwd": str(web_repo),
            "lastUserInput": "¿Qué hace este archivo?",
        })
        self.assertEqual(question, {})

    def test_stop_autopilot_conditions(self):
        plan = self.repo / "docs" / "improvement-plan.md"
        plan.write_text("- [x] done\n- [ ] next item\n", encoding="utf-8")
        marker = self.repo / ".git" / "standard-autopilot"

        self.assertEqual(
            antigravity_hook.dispatch("stop", {"conversationId": "s-stop", "cwd": str(self.repo), "fullyIdle": True, "terminationReason": "NO_TOOL_CALL"}),
            {"decision": "allow"},
        )
        marker.write_text("", encoding="utf-8")

        for blocked_case in (
            {"fullyIdle": False, "terminationReason": "NO_TOOL_CALL"},
            {"fullyIdle": True, "terminationReason": "USER_CANCELED"},
            {"fullyIdle": True, "terminationReason": "ERROR"},
            {"fullyIdle": True, "terminationReason": "NO_TOOL_CALL", "continuationActive": True},
        ):
            res = antigravity_hook.dispatch("stop", {"conversationId": "s-stop", "cwd": str(self.repo), **blocked_case})
            self.assertEqual(res, {"decision": "allow"}, blocked_case)

        for reason in ("NO_TOOL_CALL", "model_stop"):
            res = antigravity_hook.dispatch("stop", {
                "conversationId": f"s-stop-{reason}-{uuid.uuid4().hex[:8]}",
                "cwd": str(self.repo),
                "fullyIdle": True,
                "terminationReason": reason,
            })
            self.assertEqual(res["decision"], "continue", reason)
            self.assertIn("1 pending", res["reason"])

    def test_cli_entrypoint_handles_utf8_bom_and_bad_json(self):
        payload = json.dumps({"cwd": str(self.repo), "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}})
        ran = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "antigravity_hook.py"), "pre-tool"],
            input=b"\xef\xbb\xbf" + payload.encode("utf-8"),
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertEqual(json.loads(ran.stdout.decode("utf-8")), {"decision": "allow"})

        bad = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "antigravity_hook.py"), "post-tool"],
            input="not json",
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(bad.returncode, 0)
        self.assertEqual(json.loads(bad.stdout), {})


class RouterAndComplianceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_home = os.environ.get("STANDARDS_HOME")
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        self.old_ag_mcp = os.environ.get("ANTIGRAVITY_MCP_CONFIG")
        os.environ["ANTIGRAVITY_MCP_CONFIG"] = str(self.root / "missing-ag-mcp.json")

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("STANDARDS_HOME", None)
        else:
            os.environ["STANDARDS_HOME"] = self.old_home
        if self.old_ag_mcp is None:
            os.environ.pop("ANTIGRAVITY_MCP_CONFIG", None)
        else:
            os.environ["ANTIGRAVITY_MCP_CONFIG"] = self.old_ag_mcp

    def test_router_client_antigravity_schema_and_browser_fallback(self):
        schema = json.loads((ROOT / "schemas" / "route-decision.schema.json").read_text(encoding="utf-8"))
        bare = repo(self.root / "bare", {"package.json": {"dependencies": {"react": "19"}}, "src/app.jsx": "x\n"})
        decision = router.decide("Mejora el diseño de la página", bare, client="antigravity", session="ag-1")
        self.assertEqual(workplan.check_schema(decision, schema, "decision"), [])
        self.assertEqual(decision["owner"], "session")
        browser = next(c for c in decision["capabilities"] if c["capability"] == "browser-test")
        self.assertEqual(browser["provider"], "antigravity-browser")

        # When Playwright is installed in the project, Playwright stays first.
        web_repo = repo(self.root / "web", WEB)
        with_pw = router.decide("Mejora el diseño de la página", web_repo, client="antigravity", session="ag-2")
        browser_pw = next(c for c in with_pw["capabilities"] if c["capability"] == "browser-test")
        self.assertEqual(browser_pw["provider"], "playwright-test")
        self.assertEqual(router.check(), [])

    def test_tos_compliance_and_model_catalog(self):
        catalog = yaml.safe_load((ROOT / "settings" / "models.yml").read_text(encoding="utf-8"))
        ag_entries = [m for m in catalog["models"] if m.get("executor") == "antigravity"]
        self.assertEqual({m["id"] for m in ag_entries}, EXPECTED_ANTIGRAVITY_MODELS)
        for entry in ag_entries:
            self.assertEqual(entry["cost"], "subscription", entry["id"])
            self.assertEqual(entry["scope"], "antigravity-native", entry["id"])
            self.assertIn(entry["data"]["stores"], {"yes", "no", "unknown"})
            self.assertIn(entry["data"]["trains"], {"yes", "no", "unknown"})

        providers_cfg = yaml.safe_load((ROOT / "settings" / "providers.yml").read_text(encoding="utf-8"))["providers"]
        self.assertEqual(providers_cfg["antigravity-cli"]["status"], "no-adapter")
        self.assertEqual(providers_cfg["antigravity-cli"]["cost"], "subscription")
        self.assertEqual(providers_cfg["gemini"]["status"], "adapter")
        self.assertEqual(providers_cfg["gemini"]["key_env"], "GEMINI_API_KEY")

        orch_cfg = orchestrate.policy()
        self.assertNotIn("antigravity", orch_cfg["executors"])
        for task, candidates in orch_cfg["tasks"].items():
            self.assertNotIn("antigravity", candidates, task)

        # analyze.coverage must never schedule antigravity or claude-code native subscription models.
        orch_cfg["executors"]["colibri"]["home"] = str(self.root / "colibri")
        records = analyze.coverage(orch_cfg, {}, {"ollama": {"up": False}, "opencode": {}}, catalog, listings={}, known={})
        self.assertFalse([r for r in records if r.get("executor") in {"antigravity", "claude-code"}])
        self.assertTrue((ROOT / "hooks" / "reinject.py").is_file())
        self.assertIn("reinject.py", standard.ANTIGRAVITY_HOOK_MODULES)


class HandoffWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old_env = {
            k: os.environ.get(k)
            for k in ("STANDARDS_HOME", "STANDARDS_NO_SUPERVISOR", "PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOT")
        }
        os.environ["STANDARDS_HOME"] = str(self.root / "home")
        os.environ["STANDARDS_NO_SUPERVISOR"] = "1"
        os.environ["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
        self.repo = self.root / "project"
        standard.init_repo(self.repo, {"profile": "software", "name": "project", "setup_done": True, "description": "Sample."})
        standard.git_add_all(self.repo)
        (self.repo / "src" / "sub").mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_handoff_api_cli_and_subfolder_matching(self):
        first = handoff.add_task(
            self.repo,
            "Fix parser edge case",
            "Handle empty rows in src/parser.py",
            allowed=["src/parser.py", "tests/test_parser.py"],
            verify="python -m unittest tests.test_parser",
        )
        self.assertEqual(first["state"], "pending")
        self.assertEqual(first["assigned_by"], "claude")
        self.assertEqual(first["assigned_to"], "antigravity")

        # Subfolder lookup resolves to the same git repository key.
        from_sub = handoff.list_tasks(self.repo / "src" / "sub", state="open")
        self.assertEqual([t["id"] for t in from_sub], [first["id"]])

        # CLI round-trip: add, list, start, done, block, cancel.
        cli_add = subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "handoff.py"), "add",
                "--repo", str(self.repo),
                "--title", "Add docs note",
                "--task", "Document CLI flags",
                "--allow", "README.md",
                "--verify", "python scripts/standard.py check .",
                "--json",
            ],
            capture_output=True, text=True, check=True, timeout=30,
        )
        second = json.loads(cli_add.stdout)
        self.assertEqual(len(handoff.list_tasks(self.repo, state="open")), 2)

        subprocess.run([sys.executable, str(ROOT / "scripts" / "handoff.py"), "start", first["id"]], check=True, capture_output=True, timeout=30)
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "handoff.py"), "done", first["id"], "--commit", "abc1234", "--summary", "2 tests pass"],
            check=True, capture_output=True, timeout=30,
        )
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "handoff.py"), "block", second["id"], "--reason", "Need owner choice on flag name"],
            check=True, capture_output=True, timeout=30,
        )
        self.assertEqual(handoff.list_tasks(self.repo, state="open"), [])
        all_rows = {row["id"]: row for row in handoff.list_tasks(self.repo, state="all")}
        self.assertEqual((all_rows[first["id"]]["state"], all_rows[first["id"]]["commit_sha"]), ("done", "abc1234"))
        self.assertEqual((all_rows[second["id"]]["state"], all_rows[second["id"]]["result"]), ("blocked", "Need owner choice on flag name"))

        third = handoff.add_task(self.repo, "Cleanup", "Cancel test")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "handoff.py"), "cancel", third["id"]], check=True, capture_output=True, timeout=30)
        self.assertEqual(handoff.list_tasks(self.repo, state="cancelled")[0]["id"], third["id"])

    def test_continue_assigned_phrase_matching(self):
        for yes in (
            "continuar con las tareas asignadas",
            "Por favor, continúa con las tareas asignadas.",
            "sigue con las tareas asignadas",
            "retoma las tareas asignadas",
            "ejecuta las tareas asignadas",
            "continue with the assigned tasks",
            "run assigned tasks",
            "work on the assigned tasks",
            "/assigned-tasks",
            "/assigned-tasks please",
            "/standards:assigned-tasks",
            "/assigned",
        ):
            self.assertTrue(handoff.is_continue_assigned(yes), yes)
        for no in (
            "",
            "¿continuar con las tareas asignadas?",
            "/assigned-tasks?",
            "/assigned-other",
            "should I continue with the assigned tasks?",
            "cuales son las tareas asignadas",
            "Corrige el parser",
        ):
            self.assertFalse(handoff.is_continue_assigned(no), no)

    def test_claude_startup_and_router_queue_antigravity_automatically(self):
        task = handoff.add_task(self.repo, "Build module", "Implement helper")
        handoff.update_task(task["id"], "done", commit_sha="deadbeef", result="passed")
        startup = session_probe.context(self.repo, client="claude")
        self.assertIn("Antigravity handoff: Claude Code leads", startup)
        self.assertIn("automatically without asking", startup)
        self.assertNotIn("ask the owner whether to use Antigravity", startup)
        self.assertIn("Never invoke agy directly", startup)
        self.assertIn("1 done", startup)

        limits = {"owner": "session", "task_ttl_h": 12, "max_context_chars": 2400, "local_only": False, "privacy": "personal-public", "cost_mode": "existing-subscription", "why_local": ""}
        decision = router.decide("Agrega validación al módulo", self.repo, client="claude", limits=limits, session="cl-1")
        rendered = router.render(decision, limit=2400)
        self.assertIn("Queue Antigravity tasks automatically without asking", rendered)
        self.assertNotIn("ask the owner whether to use Antigravity", rendered)
        self.assertIn("handoff.py add (never run agy)", rendered)

    def test_antigravity_session_start_and_pre_invocation_handoff(self):
        t1 = handoff.add_task(
            self.repo,
            "Fix bug A",
            "Update src/a.py and tests/test_a.py",
            allowed=["src/a.py", "tests/test_a.py"],
            verify="python -m unittest tests.test_a",
        )
        start = antigravity_hook.dispatch("session-start", {"conversationId": "ag-h1", "cwd": str(self.repo)})
        start_msg = start["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn(f"Claude Code assigned 1 task(s) for this repository ({t1['id']})", start_msg)
        self.assertIn('Do not start them until the owner says "continuar con las tareas asignadas"', start_msg)
        self.assertNotIn("ask the owner whether to use Antigravity", start_msg)

        # Normal prompt does not trigger assigned task handoff injection.
        other = antigravity_hook.dispatch("pre-invocation", {
            "conversationId": "ag-h1",
            "cwd": str(self.repo),
            "lastUserInput": "Corrige el título del README",
        })
        other_msg = other["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertNotIn("Claude Code handoff active", other_msg)

        # Activation prompt injects assigned tasks and skips supervisor resume_plans.
        from unittest import mock
        with mock.patch.object(route_prompt, "resume_plans") as mock_resume:
            activated = antigravity_hook.dispatch("pre-invocation", {
                "conversationId": "ag-h2",
                "cwd": str(self.repo),
                "lastUserInput": "continuar con las tareas asignadas",
            })
        mock_resume.assert_not_called()
        msg = activated["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Claude Code handoff active", msg)
        self.assertIn(t1["id"], msg)
        self.assertIn("Fix bug A", msg)
        self.assertIn("handoff.py", msg)

    def test_stop_hook_auto_continues_assigned_tasks_with_stall_limit(self):
        t1 = handoff.add_task(self.repo, "Task one", "Edit a.py")
        t2 = handoff.add_task(self.repo, "Task two", "Edit b.py")

        inv = antigravity_hook.dispatch("pre-invocation", {
            "conversationId": "ag-stop-1",
            "cwd": str(self.repo),
            "lastUserInput": "/assigned-tasks",
        })
        inv_msg = inv["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn(t1["id"], inv_msg)
        self.assertIn(t2["id"], inv_msg)

        # First Stop establishes baseline snapshot for the 2 open tasks and continues.
        stop1 = antigravity_hook.dispatch("stop", {
            "conversationId": "ag-stop-1",
            "cwd": str(self.repo),
            "fullyIdle": True,
            "terminationReason": "NO_TOOL_CALL",
        })
        self.assertEqual(stop1["decision"], "continue")
        self.assertIn("2 open assigned tasks remain", stop1["reason"])
        self.assertIn(t1["id"], stop1["reason"])

        # Completing t1 changes the snapshot, resets stalls, and continues for t2.
        handoff.update_task(t1["id"], "in_progress")
        handoff.update_task(t1["id"], "done", commit_sha="abc1234", result="done t1")
        stop2 = antigravity_hook.dispatch("stop", {
            "conversationId": "ag-stop-1",
            "cwd": str(self.repo),
            "fullyIdle": True,
            "terminationReason": "model_stop",
        })
        self.assertEqual(stop2["decision"], "continue")
        self.assertIn("1 open assigned task remains", stop2["reason"])
        self.assertIn(t2["id"], stop2["reason"])

        # Stalling twice with no queue progress clears the marker and allows Stop.
        stall1 = antigravity_hook.dispatch("stop", {
            "conversationId": "ag-stop-1",
            "cwd": str(self.repo),
            "fullyIdle": True,
            "terminationReason": "NO_TOOL_CALL",
        })
        self.assertEqual(stall1["decision"], "continue")
        stall2 = antigravity_hook.dispatch("stop", {
            "conversationId": "ag-stop-1",
            "cwd": str(self.repo),
            "fullyIdle": True,
            "terminationReason": "NO_TOOL_CALL",
        })
        self.assertEqual(stall2, {"decision": "allow"})

        # Re-activating via /standards:assigned-tasks and finishing t2 allows clean Stop.
        antigravity_hook.dispatch("pre-invocation", {
            "conversationId": "ag-stop-2",
            "cwd": str(self.repo),
            "lastUserInput": "/standards:assigned-tasks",
        })
        cont = antigravity_hook.dispatch("stop", {
            "conversationId": "ag-stop-2",
            "cwd": str(self.repo),
            "fullyIdle": True,
            "terminationReason": "NO_TOOL_CALL",
        })
        self.assertEqual(cont["decision"], "continue")
        handoff.update_task(t2["id"], "done", result="done t2")
        done_stop = antigravity_hook.dispatch("stop", {
            "conversationId": "ag-stop-2",
            "cwd": str(self.repo),
            "fullyIdle": True,
            "terminationReason": "NO_TOOL_CALL",
        })
        self.assertEqual(done_stop, {"decision": "allow"})

    def test_owner_launchers_use_interactive_agy_never_print_mode(self):
        for rel in ("scripts/agy-assigned.ps1", "scripts/agy-assigned.sh"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("/assigned-tasks", text, rel)
            self.assertTrue('"-i"' in text or " -i " in text, rel)
            self.assertNotIn(" -p ", text, rel)
            self.assertNotIn('"-p"', text, rel)
            self.assertNotIn("--print", text, rel)


if __name__ == "__main__":
    unittest.main()
