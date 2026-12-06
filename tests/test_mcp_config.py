"""MCP config blocks for Claude Code, Antigravity, and OpenCode, in the shapes the documentation gives."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import orchestrate  # noqa: E402
import router  # noqa: E402


class McpConfigTests(unittest.TestCase):
    def test_claude_code_gets_mcp_servers_with_command_and_args(self):
        block = orchestrate.mcp_config("playwright", "claude")["mcpServers"]["playwright"]
        self.assertIn("@playwright/mcp@", " ".join(block["args"]))

    def test_antigravity_gets_mcp_servers_shape_for_stdio_and_remote(self):
        stdio_block = orchestrate.mcp_config("playwright", "antigravity")["mcpServers"]["playwright"]
        self.assertIn("@playwright/mcp@", " ".join(stdio_block["args"]))
        self.assertEqual(
            orchestrate.mcp_config("microsoft-learn", "antigravity"),
            {"mcpServers": {"microsoft-learn": {"type": "http", "url": "https://learn.microsoft.com/api/mcp"}}},
        )

    def test_router_detects_antigravity_mcp_config_and_suggests_antigravity_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "mcp_config.json"
            cfg.write_text(json.dumps({"mcpServers": {"context7": {"command": "npx"}}}), encoding="utf-8")
            old = os.environ.get("ANTIGRAVITY_MCP_CONFIG")
            os.environ["ANTIGRAVITY_MCP_CONFIG"] = str(cfg)
            try:
                self.assertIn("context7", router.mcp_servers(root, "."))
            finally:
                if old is None:
                    os.environ.pop("ANTIGRAVITY_MCP_CONFIG", None)
                else:
                    os.environ["ANTIGRAVITY_MCP_CONFIG"] = old
        decision = router.decide("Fix the bug in app.py", Path(__file__).resolve().parents[1], client="antigravity", save=False)
        self.assertEqual(decision["client"], "antigravity")
        cap = {"providers": [{"id": "context7", "kind": "mcp", "runs": "local", "clients": ["claude", "antigravity"],
                              "detect": {"mcp": "context7"}}]}
        chosen = router.choose_provider("library-docs", cap, "antigravity", set(), set(), {"local_only": False}, {"mcp:context7": "trial"})
        self.assertIn("--client antigravity", chosen["requirement"])

    def test_opencode_v1_shape_is_the_default_because_both_versions_read_it(self):
        block = orchestrate.mcp_config("playwright", "opencode")
        self.assertEqual(set(block["mcp"]), {"playwright"})
        self.assertEqual((block["mcp"]["playwright"]["type"], block["mcp"]["playwright"]["enabled"]), ("local", True))

    def test_opencode_v2_groups_servers_and_has_no_enabled_field(self):
        """OpenCode 2 docs: servers go under mcp.servers, and `disabled` replaces `enabled`."""
        block = orchestrate.mcp_config("playwright", "opencode", "v2")
        server = block["mcp"]["servers"]["playwright"]
        self.assertEqual(server["type"], "local")
        self.assertNotIn("enabled", server)
        self.assertNotIn("disabled", server)
        self.assertIsInstance(server["command"], list)

    def test_a_remote_server_is_reached_by_url_and_runs_nothing_here(self):
        self.assertEqual(orchestrate.mcp_config("microsoft-learn", "claude"),
                         {"mcpServers": {"microsoft-learn": {"type": "http", "url": "https://learn.microsoft.com/api/mcp"}}})
        self.assertEqual(orchestrate.mcp_config("microsoft-learn", "opencode")["mcp"]["microsoft-learn"],
                         {"type": "remote", "url": "https://learn.microsoft.com/api/mcp", "enabled": True})
        self.assertNotIn("enabled", orchestrate.mcp_config("microsoft-learn", "opencode", "v2")["mcp"]["servers"]["microsoft-learn"])
        self.assertEqual(orchestrate.mcp_inspect("microsoft-learn")["status"], "SKIP")

    def test_an_unknown_server_is_refused(self):
        with self.assertRaises(SystemExit):
            orchestrate.mcp_config("no-such-server", "opencode", "v2")

    def test_five_new_conditional_mcp_servers_are_assess_and_disabled_by_default(self):
        catalog = {s["name"]: s for s in orchestrate.mcp_catalog()}
        for name in ("blender-mcp", "penpot-mcp", "comfyui", "cloakbrowser", "fast-anything"):
            self.assertIn(name, catalog)
            self.assertEqual(catalog[name]["status"], "assess")
            self.assertTrue(catalog[name].get("recipe"))


if __name__ == "__main__":
    unittest.main()
