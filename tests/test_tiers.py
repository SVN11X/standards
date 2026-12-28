"""Unit tests for maturity tiers (lab, standard, flagship) and public discoverability."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import standard  # noqa: E402


def git_add_all(repo: Path) -> None:
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "-c", "core.autocrlf=false", "add", "-A"], check=True, capture_output=True)


class TierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def test_lab_tier_skips_docs_and_flagship_files(self):
        repo = self.root / "lab"
        standard.init_repo(repo, {
            "profile": "software",
            "tier": "lab",
            "name": "lab",
            "setup_done": True,
            "description": "Small local experiment.",
        })
        self.assertFalse((repo / "docs" / "goals.md").exists())
        self.assertFalse((repo / "CONTRIBUTING.md").exists())
        self.assertFalse((repo / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").exists())
        self.assertTrue((repo / "README.md").is_file())
        self.assertTrue((repo / "LICENSE").is_file())
        git_add_all(repo)
        report = standard.run_check(repo)
        self.assertEqual(report.errors, [])

    def test_standard_tier_default_and_explicit_backward_compatible(self):
        for label, extra in (("implicit", {}), ("explicit", {"tier": "standard"})):
            with self.subTest(label):
                repo = self.root / f"std-{label}"
                standard.init_repo(repo, {
                    "profile": "software",
                    "name": f"std-{label}",
                    "setup_done": True,
                    "description": "Standard repository.",
                    **extra,
                })
                config = standard.read_config(repo)
                self.assertEqual(standard.resolve_tier(config)[0], "standard")
                self.assertTrue((repo / "docs" / "goals.md").is_file())
                self.assertFalse((repo / "CONTRIBUTING.md").exists())
                self.assertFalse((repo / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").exists())
                self.assertFalse((repo / ".github" / "ISSUE_TEMPLATE" / "feature_request.yml").exists())
                git_add_all(repo)
                self.assertEqual(standard.run_check(repo).errors, [])

    def test_flagship_init_and_existing_copy_onboarding_files_without_overwrite(self):
        repo = self.root / "flag-init"
        standard.init_repo(repo, {
            "profile": "software",
            "tier": "flagship",
            "name": "flag-init",
            "setup_done": True,
            "description": "Public showcase project.",
        })
        for rel in ("CONTRIBUTING.md", "CHANGELOG.md", ".github/ISSUE_TEMPLATE/bug_report.yml",
                    ".github/ISSUE_TEMPLATE/feature_request.yml", ".github/workflows/release.yml"):
            self.assertTrue((repo / rel).is_file(), rel)

        existing = self.root / "flag-adopt"
        existing.mkdir()
        (existing / "CONTRIBUTING.md").write_text("# Custom contributing\n", encoding="utf-8")
        standard.init_repo(existing, {
            "profile": "software",
            "tier": "flagship",
            "name": "flag-adopt",
            "existing": True,
            "setup_done": True,
            "description": "Adopted flagship project.",
        })
        self.assertEqual((existing / "CONTRIBUTING.md").read_text(encoding="utf-8"), "# Custom contributing\n")
        self.assertTrue((existing / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").is_file())
        self.assertTrue((existing / ".github" / "ISSUE_TEMPLATE" / "feature_request.yml").is_file())

    def test_flagship_readme_contract_fails_on_todo_owner_and_missing_sections(self):
        repo = self.root / "flag-readme"
        standard.init_repo(repo, {
            "profile": "software",
            "tier": "flagship",
            "name": "flag-readme",
            "setup_done": True,
            "description": "Flagship project.",
        })
        cfg = standard.read_config(repo)
        cfg["github"]["topics"] = ["python", "cli", "standards"]
        standard.write_config(repo, cfg)
        standard.write_instruction_files(repo, cfg)
        git_add_all(repo)

        errors = [msg for _, msg in standard.run_check(repo).errors]
        self.assertTrue(any("TODO(owner)" in msg for msg in errors), errors)

        (repo / "README.md").write_text("# flag-readme\n\nNo sections or code block.\n", encoding="utf-8")
        errors = [msg for _, msg in standard.run_check(repo).errors]
        self.assertTrue(any("Quick start" in msg for msg in errors), errors)
        self.assertTrue(any("fenced code example" in msg for msg in errors), errors)

        (repo / "README.md").write_text(
            "# flag-readme\n\nReal summary.\n\n## Quick start\n\n```bash\npython --version\n```\n\n"
            "## Contributing\n\nSee CONTRIBUTING.md.\n\n## License\n\nMIT.\n",
            encoding="utf-8",
        )
        (repo / "README.en.md").write_bytes((repo / "README.md").read_bytes())
        self.assertEqual(standard.run_check(repo).errors, [])

    def test_discoverability_and_github_labels(self):
        repo = self.root / "flag-gh"
        standard.init_repo(repo, {
            "profile": "software",
            "tier": "flagship",
            "name": "flag-gh",
            "setup_done": True,
            "description": "Flagship CLI tool.",
        })
        (repo / "README.md").write_text(
            "# flag-gh\n\nReal summary.\n\n## Quick start\n\n```bash\npython -V\n```\n\n"
            "## Contributing\n\nSee CONTRIBUTING.md.\n\n## License\n\nMIT.\n",
            encoding="utf-8",
        )
        (repo / "README.en.md").write_bytes((repo / "README.md").read_bytes())
        git_add_all(repo)
        errors = [msg for _, msg in standard.run_check(repo).errors]
        self.assertTrue(any("at least 3 github.topics" in msg for msg in errors), errors)

        with self.assertRaisesRegex(standard.StandardError, "at least 3 github.topics"):
            standard.cmd_github(repo, "OWNER/flag-gh", apply=False, prune=False, protect=False)

        cfg = standard.read_config(repo)
        cfg["github"]["topics"] = ["cli", "python", "standards"]
        standard.write_config(repo, cfg)
        commands = standard.github_commands(cfg, "OWNER/flag-gh")
        labels = {label for label, _, _ in commands}
        self.assertIn("Label good first issue", labels)
        self.assertIn("Label help wanted", labels)

        std_repo = self.root / "std-public"
        standard.init_repo(std_repo, {
            "profile": "software",
            "name": "std-public",
            "setup_done": True,
            "description": "Standard public repo.",
        })
        old_priv = os.environ.get("REPO_PRIVATE")
        os.environ["REPO_PRIVATE"] = "false"
        try:
            report = standard.Report()
            standard.check_github(standard.read_config(std_repo), report)
            self.assertEqual(report.errors, [])
            self.assertTrue(any("at least 3 github.topics" in msg for _, msg in report.warnings))
        finally:
            if old_priv is None:
                os.environ.pop("REPO_PRIVATE", None)
            else:
                os.environ["REPO_PRIVATE"] = old_priv


if __name__ == "__main__":
    unittest.main()
