"""A new repository is checked by the version that created it, not by the tag v1, which can be older."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


class NewRepositoryPin(unittest.TestCase):
    def test_every_template_pins_the_exact_version(self):
        version = yaml.safe_load((ROOT / "base" / "base.yml").read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, str(ROOT / "scripts" / "standard.py"), "templates", temp], check=True, capture_output=True)
            templates = sorted(Path(temp).glob("template-*"))
            self.assertEqual(len(templates), 6)
            for repo in templates:
                with self.subTest(template=repo.name):
                    self.assertIn(f"standard: SVN11X/standards@v{version}\n", (repo / ".standard.yml").read_text(encoding="utf-8"))
                    self.assertIn(f"check.yml@v{version}\n", (repo / ".github" / "workflows" / "standard.yml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
