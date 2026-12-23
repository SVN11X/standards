"""free_models.py renews a free model check only when the page supports it. No network."""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "hooks")]
import free_models  # noqa: E402
import session_probe  # noqa: E402

KEPT = "Its provider follows a zero-retention policy and does not use your data for model training."
NAMES = {"good-free": "Good Free", "paid-free": "Paid Free", "old-free": "Old Free", "quiet-free": "Quiet Free",
         "except-free": "Except Free", "struck-free": "Struck Free", "new-free": "New Free"}


def row(*cells, tag="td"):
    return "<tr>" + "".join(f"<{tag}>{cell}</{tag}>" for cell in cells) + "</tr>"


def page(deprecated=True):
    """A hand-written page with the structure of the official one."""
    head = lambda cells: "<table><thead>" + row(*cells, tag="th") + "</thead><tbody>"
    ends = "".join(row(name, ident, "<code>https://example.invalid</code>", "-") for ident, name in NAMES.items())
    prices = ""
    for name in NAMES.values():
        cost = "$1.00" if name == "Paid Free" else "<del>Free</del> $1" if name == "Struck Free" else "Free"
        prices += row(name, cost, "Free", "Free", "-")
    said = "".join(f"<li>{name} is free on OpenCode for a limited time. "
                   f"{'The team collects feedback.' if name == 'Quiet Free' else KEPT}</li>" for name in NAMES.values())
    old = head(free_models.DEPRECATED_HEAD) + row("Old Free", "January 1, 2026") + "</tbody></table>"
    return (f'<h2 id="endpoints">E</h2>{head(free_models.ENDPOINT_HEAD)}{ends}</tbody></table>'
            f'<h2 id="pricing">P</h2>{head(free_models.PRICE_HEAD)}{prices}</tbody></table>'
            f'<h3 id="free-models">F</h3><ul>{said}</ul><h3 id="deprecated-models">D</h3>{old if deprecated else ""}'
            '<h2 id="privacy">V</h2><p>Zero retention, except:</p><ul><li>Except Free: retained for 30 days.</li></ul>')


class Judge(unittest.TestCase):
    def verdict(self, model, text=None):
        return free_models.judge(free_models.parse(text or page()), model)

    def test_free_with_stated_data_use(self):
        self.assertTrue(self.verdict("opencode/good-free")[0])

    def test_everything_else_is_refused(self):
        for model, reason in (("opencode/paid-free", "as free"), ("opencode/struck-free", "as free"),
                              ("opencode/old-free", "deprecated"), ("opencode/quiet-free", "does not state"),
                              ("opencode/except-free", "exception"), ("opencode/gone-free", "does not list"),
                              ("other/good-free", "not an OpenCode")):
            ok, why = self.verdict(model)
            self.assertFalse(ok, model)
            self.assertIn(reason, why, model)

    def test_an_added_condition_stops_the_renewal(self):
        self.assertFalse(self.verdict("opencode/good-free", page().replace(KEPT, KEPT + " Except for logs."))[0])

    def test_malformed_page(self):
        for text in ("", "<html><table><tr><td>good-free", page(deprecated=False),
                     page().replace("Cached Write", "Other"), page().replace('id="privacy"', 'id="x"')):
            self.assertFalse(self.verdict("opencode/good-free", text or "x")[0])

    def test_only_the_https_host(self):
        self.assertTrue(free_models.allowed_url(free_models.URL))
        for url in ("http://opencode.ai/docs", "https://example.com/", "https://opencode.ai.example.com/",
                    "https://user@opencode.ai/", "https://opencode.ai:8443/"):
            self.assertFalse(free_models.allowed_url(url), url)


class Renew(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"STANDARDS_HOME": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.tmp.cleanup)
        patch = mock.patch.object(free_models, "fetch", side_effect=lambda: page())
        self.fetch = patch.start()
        self.addCleanup(patch.stop)

    def write(self, checked="2020-01-01", ids=("good-free", "paid-free")):
        self.data = {"folders": [{"path": "C:/x", "class": "work"}], "cost_mode": "free-strict",
                     "free_models": [{"id": f"opencode/{i}", "checked": checked, "data_use": "trains"} for i in ids],
                     "free_providers": [{"id": "openrouter", "checked": "2020-01-01"}]}
        (self.home / "local.yml").write_text(yaml.safe_dump(self.data), encoding="utf-8")

    def renew(self, **kwargs):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            free_models.renew(**kwargs)
        return out.getvalue()

    def read(self, name="local.yml"):
        return yaml.safe_load((self.home / name).read_text(encoding="utf-8"))

    def test_renews_and_keeps_everything_else(self):
        self.write()
        self.renew()
        after = self.read()
        good, paid = after["free_models"]
        self.assertEqual(good, {"id": "opencode/good-free", "checked": dt.date.today().isoformat(),
                                "data_use": "trains", "source": free_models.URL, "by": "auto"})
        self.assertEqual(paid, self.data["free_models"][1])
        self.assertEqual(len(after["free_models"]), 2)  # new-free is on the page and is never added
        for key in ("folders", "cost_mode", "free_providers"):
            self.assertEqual(after[key], self.data[key])
        self.assertEqual(self.read("local.yml.bak"), self.data)
        self.assertIn("unchanged opencode/paid-free", (self.home / "free_models.log").read_text(encoding="utf-8"))

    def test_dry_run_writes_nothing(self):
        self.write()
        self.assertIn("would renew opencode/good-free", self.renew(dry_run=True, if_due=True))
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["local.yml"])

    def test_a_failed_request_changes_nothing(self):
        self.write()
        self.fetch.side_effect = OSError("offline")
        self.assertIn("nothing changed", self.renew())
        self.assertEqual(self.read(), self.data)

    def test_not_due_means_no_request(self):
        self.write(checked=dt.date.today().isoformat())
        self.renew(if_due=True)
        self.fetch.assert_not_called()

    def test_due_five_days_before_the_limit(self):
        self.write(checked=(dt.date.today() - dt.timedelta(days=25)).isoformat())
        self.renew(if_due=True)
        self.assertEqual(self.fetch.call_count, 1)

    def test_one_attempt_a_day_also_after_a_failure(self):
        self.write()
        self.fetch.side_effect = OSError("offline")
        self.renew(if_due=True)
        self.renew(if_due=True)
        self.assertEqual(self.fetch.call_count, 1)

    def test_no_local_file_means_no_request(self):
        self.renew()
        self.fetch.assert_not_called()
        self.assertFalse((self.home / "local.yml").exists())

    def test_the_hook_starts_it_and_can_be_turned_off(self):
        script = ROOT / "scripts" / "orchestrate.py"
        with mock.patch.object(session_probe.subprocess, "Popen") as popen:
            os.environ.pop("STANDARDS_NO_RENEW", None)
            session_probe.renew_free_models(script)
            popen.assert_not_called()  # no local.yml
            self.write()
            session_probe.renew_free_models(script)
            self.assertEqual(popen.call_args.args[0][2:], ["renew", "--if-due"])
            popen.reset_mock()
            with mock.patch.dict(os.environ, {"STANDARDS_NO_RENEW": "1"}):
                session_probe.renew_free_models(script)
            popen.assert_not_called()

    def test_the_hook_counts_only_fresh_checks(self):
        today = dt.date.today().isoformat()
        entries = [{"id": "a", "checked": today}, {"id": "b", "checked": "2020-01-01"}, {"id": "c"}, "d"]
        self.assertEqual(session_probe.fresh_count(entries, ROOT / "scripts" / "orchestrate.py"), 1)


if __name__ == "__main__":
    unittest.main()
