"""The guard hook covers the PowerShell tool as well as Bash.
Run: python -m unittest discover -s tests"""
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hooks"))
import guard  # noqa: E402


def decision(tool: str, command: str) -> str | None:
    result = guard.decide({"tool_name": tool, "tool_input": {"command": command}, "cwd": str(ROOT)})
    return result["hookSpecificOutput"]["permissionDecision"] if result else None


class GuardPowerShell(unittest.TestCase):
    def test_hook_is_registered_for_both_shells(self):
        config = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        groups = [g for g in config["hooks"]["PreToolUse"] if any("guard.py" in h["command"] for h in g["hooks"])]
        for tool in ("Bash", "PowerShell"):
            self.assertTrue(any(re.fullmatch(g["matcher"], tool) for g in groups), tool)

    def test_destructive_commands_ask(self):
        for command in ("git reset --hard HEAD~1", "git push --force origin main", "Remove-Item -Recurse -Force docs",
                        "Remove-Item docs -r", "rm -r docs", "ri docs -rec -Force", "del docs -Recurse",
                        "Get-ChildItem docs -Recurse | Remove-Item", "gci -r | ForEach-Object { Remove-Item $_ }"):
            with self.subTest(command):
                self.assertEqual(decision("PowerShell", command), "ask")

    def test_ordinary_commands_pass(self):
        for command in ("git status", "git rm -r docs", "Remove-Item notes.txt", "Get-ChildItem -Recurse docs",
                        "rm notes.txt; Get-ChildItem -Recurse docs"):
            with self.subTest(command):
                self.assertIsNone(decision("PowerShell", command))

    def test_only_a_deletion_inside_a_temporary_folder_passes(self):
        inside = ('Remove-Item -Recurse -Force "C:/scratch/probe"', "rm $env:TEMP\\probe -Recurse")
        outside = ("Remove-Item -Recurse C:/scratch", "Remove-Item C:/scratch/probe, docs -Recurse",
                   "Remove-Item C:/scratch/../docs -Recurse", "Remove-Item C:/scratch/* -Recurse",
                   "Remove-Item C:/scratch/probe -Recurse; Remove-Item docs -Recurse", "Remove-Item /tmp/probe -Recurse",
                   "$env:TEMP = 'C:/work'; Remove-Item $env:TEMP/probe -Recurse")
        with mock.patch.dict(os.environ, {"TEMP": "C:\\scratch"}), \
                mock.patch.object(guard, "scratch_roots", return_value=["c:/scratch", "/tmp"]):
            for commands, expected in ((inside, None), (outside, "ask")):
                for command in commands:
                    with self.subTest(command):
                        self.assertEqual(decision("PowerShell", command), expected)

    def test_bash_rules_do_not_change(self):
        self.assertIsNone(decision("Bash", "rm -r docs"))
        self.assertEqual(decision("Bash", "rm -rf docs"), "ask")


if __name__ == "__main__":
    unittest.main()
