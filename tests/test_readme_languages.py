"""The README in Spanish with its English version: templates, warnings and the flagship headings."""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import standard  # noqa: E402
import text_check  # noqa: E402

SPANISH = ("[Read this page in English](README.en.md)\n\n# demo\n\n![Una caja con tres partes.](docs/a.svg)\n\n"
           + "Este proyecto guarda las recetas de la casa para que cualquiera las encuentre sin preguntar. " * 5)
ENGLISH = ("[Lee esta página en español](README.md)\n\n# demo\n\n![A box with three parts.](docs/a.svg)\n\n"
           + "This project keeps the recipes of the house so that anyone can find them without asking. " * 5)


class ReadmeLanguages(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)

    def write(self, spanish=None, english=None):
        for name, text in (("README.md", spanish), ("README.en.md", english)):
            if text is not None:
                (self.repo / name).write_text(text, encoding="utf-8")

    def report(self):
        report = standard.Report()
        standard.check_readme_languages(self.repo, report)
        return report

    def test_a_complete_pair_is_clean(self):
        self.write(SPANISH, ENGLISH)
        report = self.report()
        self.assertEqual((report.errors, report.warnings), ([], []))

    def test_missing_english_version_warns_now_and_fails_later(self):
        self.write(SPANISH)
        report = self.report()
        self.assertEqual(report.errors, [])
        self.assertEqual([where for where, _ in report.warnings], ["README.en.md"])
        with mock.patch.object(standard, "base_config", return_value={**standard.base_config(), "version": "2.0.0"}):
            self.assertEqual([where for where, _ in self.report().errors], ["README.en.md"])

    def test_wrong_language_missing_link_and_missing_picture(self):
        self.write(ENGLISH, "# demo\n\nShort text.\n")
        messages = [f"{where}: {message}" for where, message in self.report().warnings]
        self.assertTrue(any(m.startswith("README.md: Is not in Spanish") for m in messages), messages)
        self.assertTrue(any(m.startswith("README.en.md: Does not link README.md") for m in messages), messages)
        self.assertTrue(any(m.startswith("README.en.md: Has no picture") for m in messages), messages)

    def test_mermaid_warns_and_does_not_count_as_a_picture(self):
        self.write(SPANISH.replace("![Una caja con tres partes.](docs/a.svg)", "```mermaid\nflowchart TD\n  A --> B\n```"), ENGLISH)
        messages = [message for where, message in self.report().warnings if where == "README.md"]
        self.assertEqual(len(messages), 2, messages)
        self.assertTrue(any("Mermaid" in m for m in messages) and any("no picture" in m for m in messages), messages)

    def test_an_english_description_warns_and_a_spanish_one_does_not(self):
        for text, expected in (("Tools for the study of maps.", 1), ("Reglas para ordenar proyectos.", 0), ("Radar de empleo.", 0)):
            report = standard.Report()
            standard.check_github({"tier": "standard", "github": {"description": text}}, report)
            self.assertEqual(sum("in English" in m for _, m in report.warnings), expected, text)

    def test_init_writes_both_pages_and_they_link_each_other(self):
        repo = self.repo / "demo"
        standard.init_repo(repo, {"profile": "software", "name": "demo", "setup_done": True, "description": "Demo."})
        spanish, english = ((repo / n).read_text(encoding="utf-8") for n in ("README.md", "README.en.md"))
        self.assertIn("(README.en.md)", spanish)
        self.assertIn("## Inicio rápido", spanish)
        self.assertIn("(README.md)", english)
        self.assertNotIn("{{", spanish + english)

    def test_flagship_accepts_spanish_headings(self):
        config = {"tier": "flagship"}
        self.write("# demo\n\n## Inicio rápido\n\n```bash\nls\n```\n\n## Contribuir\n\nx\n\n## Licencia\n\nMIT\n")
        report = standard.Report()
        standard.check_readme_contract(self.repo, config, report)
        self.assertEqual(report.errors, [])

    def test_the_published_skills_repository_follows_the_format(self):
        out = self.repo / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            standard.cmd_skills_repo(out)
        repo = out / "repo"
        report = standard.Report()
        standard.check_readme_languages(repo, report)
        self.assertEqual((report.errors, report.warnings), ([], []))
        for page in ("README.md", "README.en.md", "docs/reference.md"):
            text = (repo / page).read_text(encoding="utf-8")
            self.assertEqual([name for name in standard.skill_names() if f"| `{name}` |" not in text], [], page)
            for link in re.findall(r"\]\(([^)#\s]+)", text):
                if not link.startswith("http"):
                    self.assertTrue(((repo / page).parent / link).exists(), f"{page}: {link}")

    def test_every_readme_of_this_repository_follows_the_format(self):
        folders = [ROOT] + sorted(path.parent for path in ROOT.glob("*/README.md"))
        self.assertGreater(len(folders), 1)
        for folder in folders:
            with self.subTest(folder=folder.name):
                report = standard.Report()
                standard.check_readme_languages(folder, report)
                self.assertEqual((report.errors, report.warnings), ([], []))
                for name in ("README.md", "README.en.md"):
                    for link in re.findall(r"\]\(([^)#]+)\)", (folder / name).read_text(encoding="utf-8")):
                        if not link.startswith("http"):
                            self.assertTrue((folder / link).exists(), f"{folder.name}/{name}: {link}")

    def test_a_spanish_readme_never_leads_to_a_page_only_in_english(self):
        for readme in [ROOT / "README.md", *sorted(ROOT.glob("*/README.md"))]:
            for link in re.findall(r"\]\(([^)#:]+\.md)\)", readme.read_text(encoding="utf-8")):
                if Path(link).name not in ("README.md", "README.en.md"):
                    self.assertTrue(link.endswith(".es.md"), f"{readme.relative_to(ROOT)}: {link}")

    def test_spanish_pages_keep_the_names_and_commands_of_the_english_ones(self):
        def spans(text):
            return set(re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", "", text, flags=re.S)))

        pages = [page for folder in (".", "docs", "docs/reference", "patterns", "prompts") for page in sorted((ROOT / folder).glob("*.es.md"))]
        self.assertGreater(len(pages), 1)
        for page in pages:
            english = page.with_name(page.name.replace(".es.md", ".md"))
            with self.subTest(page=page.relative_to(ROOT).as_posix()):
                spanish, original = page.read_text(encoding="utf-8"), english.read_text(encoding="utf-8")
                self.assertEqual(text_check.language(spanish), "es")
                self.assertTrue(spanish.startswith(f"[Read this page in English]({english.name})"))
                if english.name != "AGENTS.md":
                    self.assertTrue(original.startswith(f"[Lee esta página en español]({page.name})"))
                self.assertEqual(sorted(spans(original) - spans(spanish)), [], "missing in Spanish")
                for link in re.findall(r"\]\(([^)#:]+)\)", re.sub(r"```.*?```", "", spanish, flags=re.S)):
                    self.assertTrue((page.parent / link).exists(), link)

    def test_the_skills_readme_lists_every_skill(self):
        for name in ("README.md", "README.en.md"):
            text = (ROOT / "skills" / name).read_text(encoding="utf-8")
            self.assertEqual([skill for skill in standard.skill_names() if f"| `{skill}` |" not in text], [], name)


if __name__ == "__main__":
    unittest.main()
