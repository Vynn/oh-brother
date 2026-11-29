"""The check for new versions: updates.py and /api/update, against a stand-in
for GitHub on this machine. GitHub itself is never asked (tests/__init__.py)."""

import http.server
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

import server
import updates


def release(tag, prerelease=True, draft=False, published="2026-12-01T00:40:36Z"):
    """A release as GitHub's list gives it, with only the fields the app reads."""
    return {"tag_name": tag, "prerelease": prerelease, "draft": draft, "published_at": published,
            "html_url": "https://example.com/not-used"}


RELEASES = [release("v0.7.1"), release("v0.7.0"), release("v0.6.0")]


class GitHub(http.server.BaseHTTPRequestHandler):
    """Answers every request with the server's `reply`, and notes what was asked."""

    def log_message(self, *args):   # keep the test output quiet
        pass

    def do_GET(self):
        self.server.asked.append({"path": self.path, "headers": dict(self.headers)})
        code, body, delay = self.server.reply
        time.sleep(delay)
        if isinstance(body, (list, dict)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:   # the app stopped reading
            pass


class StandIn(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


class GitHubTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.github = StandIn(("127.0.0.1", 0), GitHub)
        threading.Thread(target=cls.github.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.github.server_address[1]}/repos/x/y/releases?per_page=20"

    @classmethod
    def tearDownClass(cls):
        cls.github.shutdown()
        cls.github.server_close()

    def setUp(self):
        self.github.asked = []
        self.answer(200, RELEASES)

    def answer(self, code, body, delay=0):
        self.github.reply = (code, body, delay)


class Versions(unittest.TestCase):

    def test_tags(self):
        self.assertEqual(updates.parse("v0.7.1"), (0, 7, 1))
        self.assertEqual(updates.parse("1.10.0"), (1, 10, 0))
        for tag in ("v1.0.0-rc1", "v1.0", "latest", "", None, 7):
            self.assertIsNone(updates.parse(tag), tag)

    def test_the_highest_newer_version(self):
        n = updates.newest(RELEASES, (0, 7, 0))
        self.assertEqual(n, {"version": "0.7.1", "date": "2026-12-01",
                             "url": f"{updates.REPO_PAGE}/releases/tag/v0.7.1",
                             "how": f"{updates.REPO_PAGE}/blob/v0.7.1/README.md#updating"})
        # By version, not by order in the list; 0.10 is after 0.9
        self.assertEqual(updates.newest([release("v0.9.0"), release("v0.10.0")], (0, 8, 0))["version"], "0.10.0")

    def test_nothing_when_up_to_date_or_ahead(self):
        self.assertIsNone(updates.newest(RELEASES, (0, 7, 1)))
        self.assertIsNone(updates.newest(RELEASES, (0, 8, 0)))
        self.assertIsNone(updates.newest([], (0, 7, 0)))

    def test_what_counts(self):
        # Drafts never; pre-releases only before 1.0; odd tags and entries not at all
        self.assertIsNone(updates.newest([release("v0.8.0", draft=True)], (0, 7, 0)))
        self.assertEqual(updates.newest([release("v1.1.0")], (0, 7, 0))["version"], "1.1.0")
        self.assertIsNone(updates.newest([release("v1.1.0")], (1, 0, 0)))
        self.assertEqual(updates.newest([release("v1.1.0", prerelease=False)], (1, 0, 0))["version"], "1.1.0")
        self.assertIsNone(updates.newest([release("v2.0.0-rc1"), "v2.0.0", None, {"tag_name": 2}], (1, 0, 0)))

    def test_links_are_built_here_and_the_date_checked(self):
        n = updates.newest([{**release("v0.8.0"), "published_at": "soon"}], (0, 7, 0))
        self.assertIsNone(n["date"])
        self.assertTrue(n["url"].startswith("https://github.com/") and n["how"].startswith("https://github.com/"))
        self.assertNotIn("example.com", json.dumps(n))   # GitHub's own link isn't used


class Fetching(GitHubTest):

    def test_the_request(self):
        self.assertEqual(updates.fetch(self.url), RELEASES)
        asked, = self.github.asked
        self.assertEqual(asked["path"], "/repos/x/y/releases?per_page=20")
        self.assertEqual(asked["headers"]["User-Agent"], "Oh-Brother")
        self.assertNotIn("Cookie", asked["headers"])

    def test_answers_that_cant_be_used(self):
        cases = [(403, b'{"message": "API rate limit exceeded"}'), (429, b"{}"), (500, b""),
                 (200, b"<html>"), (200, b'{"message": "Not Found"}'),
                 (200, b"[" + b" " * updates.MAX_BYTES + b"]")]
        for code, body in cases:
            with self.subTest(code=code, body=body[:20]):
                self.answer(code, body)
                with self.assertRaises(updates.UpdateError):
                    updates.fetch(self.url)

    def test_no_answer_in_time(self):
        self.answer(200, RELEASES, delay=1.5)
        start = time.monotonic()
        with self.assertRaises(updates.UpdateError):
            updates.fetch(self.url, timeout=0.5)
        self.assertLess(time.monotonic() - start, 1.4)

    def test_nothing_there(self):
        with self.assertRaises(updates.UpdateError):
            updates.fetch("http://127.0.0.1:9/releases")

    def test_the_tests_never_reach_github(self):
        self.assertTrue(updates.RELEASES_URL.startswith("http://127.0.0.1:"))


class Checking(GitHubTest):

    def test_once_a_day_unless_asked(self):
        c = updates.Checker("0.7.0", self.url)
        c.check(if_due=True)
        self.assertEqual((c.result["ok"], c.result["newer"]["version"]), (True, "0.7.1"))
        c.check(if_due=True)
        self.assertEqual(len(self.github.asked), 1)
        c.check()   # Check now
        self.assertEqual(len(self.github.asked), 2)
        with mock.patch("time.time", return_value=time.time() + updates.EVERY_S + 1):
            c.check(if_due=True)
        self.assertEqual(len(self.github.asked), 3)

    def test_a_failed_check_keeps_what_was_found(self):
        c = updates.Checker("0.7.0", self.url)
        c.check()
        self.answer(403, b"{}")
        c.check()
        self.assertEqual((c.result["ok"], c.result["newer"]["version"]), (False, "0.7.1"))
        self.assertIsNotNone(c.result["checked_at"])

    def test_up_to_date(self):
        c = updates.Checker("0.7.1", self.url)
        c.check()
        self.assertEqual((c.result["ok"], c.result["newer"]), (True, None))


class Endpoint(GitHubTest):

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = os.path.join(tmp.name, "data")
        self.client = server.create_app(self.data, version="0.7.0", releases_url=self.url).test_client()

    def settings(self, **change):
        return self.client.post("/api/config", json=change)

    def test_the_version_is_in_meta(self):
        self.assertEqual(self.client.get("/api/meta").get_json()["version"], "0.7.0")

    def test_nothing_is_asked_until_the_answer_is_yes(self):
        u = self.client.get("/api/update").get_json()
        self.assertEqual(u, {"check": None, "dismissed": "", "ok": None, "checked_at": None, "newer": None, "error": None})
        self.settings(update_check=False)
        self.assertIsNone(self.client.get("/api/update").get_json()["ok"])
        self.assertEqual(self.github.asked, [])

    def test_on_it_asks_once_a_day(self):
        self.settings(update_check=True)
        u = self.client.get("/api/update").get_json()
        self.assertEqual((u["check"], u["ok"], u["newer"]["version"]), (True, True, "0.7.1"))
        self.client.get("/api/update")
        self.assertEqual(len(self.github.asked), 1)

    def test_check_now_asks_whatever_the_setting(self):
        for check in (None, False, True):
            with self.subTest(check=check):
                self.settings(update_check=check)
                before = len(self.github.asked)
                u = self.client.post("/api/update", json={}).get_json()
                self.assertEqual((u["ok"], len(self.github.asked)), (True, before + 1))

    def test_github_out_of_reach(self):
        self.answer(403, b'{"message": "API rate limit exceeded"}')
        self.settings(update_check=True)
        u = self.client.get("/api/update").get_json()
        self.assertEqual((u["ok"], u["newer"], u["error"]), (False, None, "403 Forbidden"))
        self.assertIsNotNone(u["checked_at"])

    def test_not_now_is_kept(self):
        self.assertEqual(self.settings(update_dismissed="0.7.1").status_code, 200)
        self.assertEqual(self.client.get("/api/update").get_json()["dismissed"], "0.7.1")
        with open(os.path.join(self.data, "config.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["update_dismissed"], "0.7.1")

    def test_settings_that_cant_be_used_are_refused(self):
        cases = [({"update_check": "yes"}, "Checking for new versions is either on or off"),
                 ({"update_check": 1}, "Checking for new versions is either on or off"),
                 ({"update_dismissed": "v0.7.1"}, "That isn't a version number"),
                 ({"update_dismissed": "soon"}, "That isn't a version number"),
                 ({"update_dismissed": 7}, "That isn't a version number")]
        for payload, msg in cases:
            with self.subTest(payload):
                resp = self.settings(**payload)
                self.assertEqual((resp.status_code, resp.get_json()), (400, {"error": msg}))

    def test_a_settings_file_that_cant_be_used(self):
        with open(os.path.join(self.data, "config.json"), "w", encoding="utf-8") as f:
            json.dump({"update_check": "yes", "update_dismissed": "<b>"}, f)
        cfg = self.client.get("/api/meta").get_json()["config"]
        self.assertEqual((cfg["update_check"], cfg["update_dismissed"]), (None, ""))
        self.client.get("/api/update")
        self.assertEqual(self.github.asked, [])


if __name__ == "__main__":
    unittest.main()
