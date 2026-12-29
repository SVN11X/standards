"""scripts/icons.py finds icons in the repositories of the owner and copies only official ones."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import icons  # noqa: E402

SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"/>\r\n'


def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false", *args],
                   check=True, capture_output=True)


class Icons(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home, self.images = Path(temp.name), Path(temp.name) / "images"
        template = self.home / "gcp-pptx-template"
        (template / "assets" / "icons").mkdir(parents=True)
        (template / "assets" / "icons" / "run.svg").write_bytes(SVG)
        catalog = {"core_icons": [{"id": "cloud-run", "name": "Cloud Run", "svg": "assets/icons/run.svg"}],
                   "community_icons": [{"id": "wordmark", "name": "Wordmark", "svg": "assets/icons/run.svg"}]}
        (template / "assets" / "icons" / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
        git(self.home, "init", "-q", str(template))
        git(template, "add", "-A")
        git(template, "commit", "-qm", "icons")
        atlas = self.home / "iconatlas" / "public" / "catalog"
        atlas.mkdir(parents=True)
        (atlas / "icons.json").write_text(json.dumps({"fields": ["name", "collection", "title"], "collections": ["logos"],
                                                      "icons": [["docker", 0, "Docker"], ["docker-2", 0, "Docker"]]}), encoding="utf-8")
        self.images.mkdir()
        (self.images / "brands.yml").write_text("sources: {}\n\nicons:\n  git: {name: \"Git\", source: git, sha256: x}\n", encoding="utf-8")

    def test_find_says_which_icon_is_official_and_what_was_not_searched(self):
        found = "\n".join(icons.find(self.home, "cloud run"))
        self.assertIn("cloud-run: Cloud Run. Official", found)
        self.assertIn("sap_pptx_template is not next to this repository", found)
        docker = "\n".join(icons.find(self.home, "docker"))
        self.assertEqual(docker.count("in iconatlas, library logos"), 1)
        self.assertNotIn("Official", docker)

    def test_add_copies_the_exact_file_and_its_origin_once(self):
        icons.add(self.home, self.images, "cloud-run")
        self.assertEqual((self.images / "brands" / "cloud-run.svg").read_bytes(), SVG)
        entry = yaml.safe_load((self.images / "brands.yml").read_text(encoding="utf-8"))["icons"]["cloud-run"]
        self.assertEqual((entry["name"], entry["source"]), ("Cloud Run", "google-cloud"))
        with self.assertRaisesRegex(icons.IconError, "already"):
            icons.add(self.home, self.images, "cloud-run")

    def test_an_icon_that_is_not_official_is_not_copied(self):
        for key in ("wordmark", "docker"):
            with self.subTest(key=key), self.assertRaises(icons.IconError):
                icons.add(self.home, self.images, key)


if __name__ == "__main__":
    unittest.main()
