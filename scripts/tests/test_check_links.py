"""Tests for the remote probe in scripts/check_links.py against a local HTTP server.

Run from the repository root: python -m unittest discover -s scripts/tests
The server answers each path with a fixed behaviour, so every branch of probe() is exercised
without touching the network.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost"
import check_links  # noqa: E402

SEEN: list[tuple[str, str, str | None, str | None]] = []

# path -> (status for HEAD, status for GET)
ROUTES = {
    "/ok": (200, 200),
    "/head-not-allowed": (405, 200),
    "/head-404-get-206": (404, 206),
    "/missing": (404, 404),
    "/gone": (410, 410),
    "/forbidden": (403, 403),
    "/rate-limited": (429, 429),
    "/server-error": (503, 503),
    "/head-405-get-500": (405, 500),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:  # keep test output quiet
        pass

    def _answer(self) -> None:
        SEEN.append((self.command, self.path, self.headers.get("Range"), self.headers.get("User-Agent")))
        if self.path == "/redirect":
            self.send_response(301)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if self.path == "/slow":
            time.sleep(1.5)
        head, get = ROUTES.get(self.path, (200, 200))
        self.send_response(head if self.command == "HEAD" else get)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_HEAD = _answer
    do_GET = _answer


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        SEEN.clear()

    def probe(self, path: str, timeout: float = 5):
        url, status, issue = check_links.probe(self.base + path, timeout=timeout)
        return status, issue

    def test_a_working_url_passes_with_one_head_request(self) -> None:
        self.assertEqual(self.probe("/ok"), (200, None))
        self.assertEqual([(m, p) for m, p, _, _ in SEEN], [("HEAD", "/ok")])
        self.assertEqual(SEEN[0][3], "Engineering-Standards-Link-Check/1.0")

    def test_head_refused_falls_back_to_a_one_byte_range_get(self) -> None:
        self.assertEqual(self.probe("/head-not-allowed"), (200, None))
        self.assertEqual([(m, p, r) for m, p, r, _ in SEEN], [
            ("HEAD", "/head-not-allowed", None), ("GET", "/head-not-allowed", "bytes=0-0"),
        ])

    def test_a_head_404_is_confirmed_with_get_before_it_counts(self) -> None:
        self.assertEqual(self.probe("/head-404-get-206"), (206, None))
        self.assertEqual(self.probe("/missing"), (404, "HTTP 404"))

    def test_a_status_without_fallback_is_a_confirmed_failure(self) -> None:
        self.assertEqual(self.probe("/gone"), (410, "HTTP 410"))
        self.assertEqual([m for m, *_ in SEEN], ["HEAD"])

    def test_denied_rate_limited_and_server_errors_are_not_verified_rather_than_broken(self) -> None:
        for path, code in (("/forbidden", 403), ("/rate-limited", 429), ("/server-error", 503), ("/head-405-get-500", 500)):
            with self.subTest(path=path):
                status, issue = self.probe(path)
                self.assertEqual(status, code)
                self.assertEqual(issue, "remote server did not permit verification")
                self.assertFalse(issue.startswith("HTTP "))

    def test_redirects_are_followed(self) -> None:
        self.assertEqual(self.probe("/redirect"), (200, None))

    def test_a_timeout_is_not_verified_rather_than_broken(self) -> None:
        status, issue = self.probe("/slow", timeout=0.3)
        self.assertIsNone(status)
        self.assertTrue(issue.startswith("remote check failed"), issue)

    def test_a_refused_connection_is_not_verified_rather_than_broken(self) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url, status, issue = check_links.probe(f"http://127.0.0.1:{port}/x", timeout=2)
        self.assertIsNone(status)
        self.assertTrue(issue.startswith("remote check failed"), issue)


class RemoteUrlTests(unittest.TestCase):
    def test_urls_are_collected_once_and_stop_at_markdown_delimiters(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "a.md"
            page.write_text("[a](https://example.com/a) <https://example.com/b> https://example.com/a\n", encoding="utf-8")
            self.assertEqual(check_links.remote_urls([page]), ["https://example.com/a", "https://example.com/b"])


if __name__ == "__main__":
    unittest.main()
