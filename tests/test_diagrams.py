"""The images of docs/images/ share one style, drawn by scripts/diagrams.py."""
import json
import base64
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import diagrams  # noqa: E402

STYLE, _ = diagrams.load(diagrams.IMAGES)
CARD = {"role": "rule", "icon": "rules", "es": ["Reglas", "del proyecto"], "en": ["Rules", "of the project"]}


def spec(**changes):
    return {"format": "steps", "title": {"es": "Título", "en": "Title"}, "alt": {"es": "Alt", "en": "Alt"}, "cards": [CARD, CARD, CARD], **changes}


def contrast(one, two):
    def light(color):
        parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    high, low = sorted((light(one), light(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class Diagrams(unittest.TestCase):
    def test_the_images_of_this_repository_follow_the_style(self):
        self.assertEqual(diagrams.problems(diagrams.IMAGES), [])

    def test_no_page_of_docs_has_a_native_diagram(self):
        pages = [page.name for page in (ROOT / "docs").rglob("*.md") if "```mermaid" in page.read_text(encoding="utf-8")]
        self.assertEqual(pages, [])

    def test_steps_have_numbers_and_arrows_and_compare_does_not(self):
        steps, compare = diagrams.draw(STYLE, spec(), "es"), diagrams.draw(STYLE, spec(format="compare"), "es")
        self.assertEqual((steps.count("<circle"), compare.count("<circle")), (3, 0))
        ET.fromstring(steps)
        ET.fromstring(diagrams.draw(STYLE, spec(format="compare", cards=[CARD] * 4), "en"))

    def test_a_text_that_does_not_fit_or_an_unknown_style_stops(self):
        for change in ({"es": ["Un nombre demasiado largo", "x"]}, {"es": ["x", "palabras " * 12]}, {"role": "pink"}, {"icon": "cat"}):
            with self.subTest(change=change), self.assertRaises(diagrams.DiagramError):
                diagrams.draw(STYLE, spec(cards=[{**CARD, **change}, CARD]), "es")
        with self.assertRaises(diagrams.DiagramError):
            diagrams.draw(STYLE, spec(format="spiral"), "es")

    def test_an_edited_image_and_an_undeclared_one_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "images"
            shutil.copytree(diagrams.IMAGES, folder)
            edited = folder / "hooks.es.svg"
            edited.write_text(edited.read_text(encoding="utf-8").replace("#6b21a8", "#ff00ff"), encoding="utf-8", newline="\n")
            (folder / "other.es.svg").write_text("<svg/>", encoding="utf-8")
            found = "\n".join(diagrams.problems(folder))
        self.assertIn("hooks.es.svg: is not what", found)
        self.assertIn("other.es.svg: was not drawn", found)

    def test_a_product_card_shows_its_official_icon_and_full_name(self):
        card = {"brand": "power-bi", "es": ["Se muestran", "Power BI"], "en": ["Shown", "Power BI"]}
        image = diagrams.draw(STYLE, spec(cards=[card, CARD]), "es")
        ET.fromstring(image)
        self.assertIn(base64.b64encode((diagrams.IMAGES / "brands" / "power-bi.svg").read_bytes()).decode(), image)
        for change in ({"es": ["Se muestran", "en un informe"]}, {"brand": "unknown"}):
            with self.subTest(change=change), self.assertRaises(diagrams.DiagramError):
                diagrams.draw(STYLE, spec(cards=[{**card, **change}, CARD]), "es")

    def test_an_official_icon_without_origin_or_changed_stops(self):
        def edit(path, old, new):
            path.write_bytes(path.read_bytes().replace(old, new))
        changes = {
            "is not the original": lambda f: edit(f / "brands" / "git.svg", b"#f03c2e", b"#0000ff"),
            "has no license": lambda f: edit(f / "brands.yml", b'license: "Published for diagrams and technical documentation"', b'license: ""'),
            "is missing": lambda f: (f / "brands" / "git.svg").unlink(),
        }
        for message, change in changes.items():
            with self.subTest(message=message), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp) / "images"
                shutil.copytree(diagrams.IMAGES, folder)
                change(folder)
                with self.assertRaisesRegex(diagrams.DiagramError, message):
                    diagrams.problems(folder)
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "images"
            shutil.copytree(diagrams.IMAGES, folder)
            (folder / "brands" / "other.svg").write_text("<svg/>", encoding="utf-8")
            self.assertIn("brands/other.svg: is not in brands.yml", "\n".join(diagrams.problems(folder)))

    def test_the_style_guide_credits_every_official_icon(self):
        registry = yaml.safe_load((diagrams.IMAGES / "brands.yml").read_text(encoding="utf-8"))
        for page in ("018-image-style.md", "018-image-style.es.md"):
            text = (ROOT / "docs" / page).read_text(encoding="utf-8")
            for name, icon in registry["icons"].items():
                source = registry["sources"][icon["source"]]
                rows = [row for row in text.splitlines() if row.startswith("|") and f"[{source['owner']}]({source['page']})" in row]
                with self.subTest(page=page, icon=name):
                    self.assertTrue(any(icon["name"] in row for row in rows))

    def test_a_capture_has_its_file_and_its_date(self):
        capture = {"format": "capture", "file": "terminal", "date": "2026-12-30"}
        image = diagrams.draw(STYLE, spec(**capture), "es")
        ET.fromstring(image)
        self.assertIn("Captura propia, 2026-12-30", image)
        for change in ({"date": None}, {"file": "unknown"}):
            with self.subTest(change=change), self.assertRaises(diagrams.DiagramError):
                diagrams.draw(STYLE, spec(**{**capture, **change}), "es")

    def test_another_repository_keeps_only_its_content(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with self.assertRaises(diagrams.DiagramError):
                diagrams.problems(folder)
            (folder / "diagrams.yml").write_text(json.dumps({"diagrams": {"idea": spec()}}), encoding="utf-8")
            images = diagrams.render(folder)
            self.assertEqual(images["idea.es.svg"], diagrams.draw(STYLE, spec(), "es"))
            for name, text in images.items():
                (folder / name).write_text(text, encoding="utf-8", newline="\n")
            self.assertEqual(diagrams.problems(folder), [])

    def test_before_after_shows_folders_or_ideas(self):
        side = {lang: {"label": "Antes", "places": [{"name": "Uno", "rows": ["a", "*b"]}] * 2} for lang in ("es", "en")}
        change = spec(format="before-after", before=side, after=side)
        folders, ideas = (diagrams.draw(STYLE, {**change, "marker": marker}, "es") for marker in ("folder", "dot"))
        self.assertEqual(diagrams.draw(STYLE, change, "es"), folders)
        self.assertGreater(ideas.count('r="6"'), folders.count('r="6"'))
        with self.assertRaises(diagrams.DiagramError):
            diagrams.draw(STYLE, {**change, "marker": "star"}, "es")

    def test_every_color_can_be_read(self):
        for name, role in STYLE["roles"].items():
            with self.subTest(role=name):
                self.assertGreaterEqual(contrast(STYLE["text"]["color"], role["fill"]), 7)
                self.assertGreaterEqual(contrast(STYLE["text"]["soft"], role["fill"]), 4.5)
                self.assertGreaterEqual(contrast(role["line"], role["fill"]), 3)


if __name__ == "__main__":
    unittest.main()
