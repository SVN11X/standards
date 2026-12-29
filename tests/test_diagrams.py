"""The images of docs/images/ share one style, drawn by scripts/diagrams.py."""
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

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

    def test_every_color_can_be_read(self):
        for name, role in STYLE["roles"].items():
            with self.subTest(role=name):
                self.assertGreaterEqual(contrast(STYLE["text"]["color"], role["fill"]), 7)
                self.assertGreaterEqual(contrast(STYLE["text"]["soft"], role["fill"]), 4.5)
                self.assertGreaterEqual(contrast(role["line"], role["fill"]), 3)


if __name__ == "__main__":
    unittest.main()
