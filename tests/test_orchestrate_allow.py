import contextlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import orchestrate  # noqa: E402


class RepeatedGlobs(unittest.TestCase):
    """--allow and --protect keep every glob, whether given once with several values or repeated."""

    def run_delegate(self, *extra: str) -> dict:
        seen: dict = {}

        def fake(repo, task, allowed, test, **kwargs):
            seen["allow"], seen["protect"] = list(allowed), list(kwargs.get("protect") or [])
            return {"state": "verified", "model": "fake"}

        original = orchestrate.delegate_opencode
        orchestrate.delegate_opencode = fake
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                orchestrate.main(["delegate", "opencode", "--task", "t", *extra])
        finally:
            orchestrate.delegate_opencode = original
        return seen

    def test_repeated_flags_keep_every_glob(self) -> None:
        seen = self.run_delegate("--allow", "a.py", "--allow", "b.md", "--protect", "x", "--protect", "y")
        self.assertEqual(seen["allow"], ["a.py", "b.md"])
        self.assertEqual(seen["protect"], ["x", "y"])

    def test_one_flag_with_several_globs(self) -> None:
        self.assertEqual(self.run_delegate("--allow", "a.py", "b.md")["allow"], ["a.py", "b.md"])


if __name__ == "__main__":
    unittest.main()
