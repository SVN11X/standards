"""A site that does not answer gives a warning, and a page that does not exist gives an error."""
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import slow_links  # noqa: E402


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(1.5)
        try:
            self.send_response({"/missing": 404, "/down": 503, "/blocked": 403}.get(self.path, 200))
            self.end_headers()
        except OSError:
            pass

    def log_message(self, *_):
        pass


class SlowLinks(unittest.TestCase):
    def test_each_answer_has_its_state(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        home = f"http://127.0.0.1:{server.server_port}"
        for path, kind in (("/page", "ok"), ("/blocked", "ok"), ("/missing", "error"), ("/down", "warning"), ("/slow", "warning")):
            with self.subTest(path=path):
                self.assertEqual(slow_links.state(home + path, tries=1, timeout=0.5)[0], kind)

    def test_it_finds_the_links_of_the_site_and_no_others(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "a.md").write_text("[x](https://slow.example/a.html). <https://slow.example/b> https://slow.example.org/c https://other.example/d", encoding="utf-8")
            found = slow_links.links(Path(temp), ("https://slow.example",))
        self.assertEqual(found, {"https://slow.example/a.html": "a.md", "https://slow.example/b": "a.md"})

    def test_lychee_leaves_out_exactly_these_sites(self):
        workflow = (ROOT / ".github" / "workflows" / "selftest.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count("--exclude '"), len(slow_links.SITES))
        for site in slow_links.SITES:
            self.assertIn("--exclude '^" + site.replace(".", "\\.") + "'", workflow)
        self.assertIn("python scripts/slow_links.py", workflow)


if __name__ == "__main__":
    unittest.main()
