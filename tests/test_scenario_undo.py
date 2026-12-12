import json
import re
import time
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from guest.demo_server import server


class ScenarioUndo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name)
        config = patch.multiple(server, DATA=data, DB=data / "test.sqlite", LAST_SAVE={},
                                SUBMIT_MARKER=data / "dispatch.submit",
                                SEED=Path(__file__).resolve().parents[1] / "demo_data/seed.json")
        config.start()
        self.addCleanup(config.stop)
        server.init()
        http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{http.server_port}"

    def post(self, path, **fields):
        with urlopen(self.url + path, urlencode(fields).encode(), timeout=5) as response:
            return response.read().decode()

    def save(self, path, **fields):
        at = time.time_ns() // 1_000_000
        server.SUBMIT_MARKER.write_text(json.dumps({"at": at, "trigger": "120,480", "token": "dispatch-1"}))
        html = self.post(path, _at=at, _trigger="120,480", **fields)
        self.assertEqual(html.count("<button"), 1)
        self.assertNotIn("Ctrl+Shift+Z", html)
        return re.search(r"token.value = '([^']+)'", html).group(1)

    def test_manual_save_never_offers_undo(self):
        for path, fields in [("/crm/drafts", {"name": "Manual"}),
                             ("/support/assign", {"id": "T-201", "category": "Technik"})]:
            page = self.post(path, _at=time.time_ns() // 1_000_000, _trigger="120,480", **fields)
            self.assertNotIn("token.value", page)
            self.assertNotIn("/undo", page)
            self.assertEqual(page.count("<button"), 1)

    def test_manual_change_invalidates_previous_agent_token(self):
        token = self.save("/support/assign", id="T-201", category="Technik")
        self.post("/support/assign", id="T-201", category="Abrechnung")
        with self.assertRaises(HTTPError) as stale:
            self.post("/support/undo", token=token)
        self.assertEqual(stale.exception.code, 409)

    def test_mismatched_or_expired_agent_gesture_is_not_reversible(self):
        at = time.time_ns() // 1_000_000
        for trigger, timestamp in [("0,0", at), ("120,480", at - 5000)]:
            server.SUBMIT_MARKER.write_text(json.dumps({"at": timestamp, "trigger": trigger, "token": "d"}))
            page = self.post("/crm/drafts", name="Manual", _at=at, _trigger="120,480")
            self.assertNotIn("token.value", page)

    def test_only_latest_draft_once(self):
        first = self.save("/crm/drafts", name="First")
        second = self.save("/crm/drafts", name="Second")
        with self.assertRaises(HTTPError) as stale:
            self.post("/crm/undo", token=first)
        self.assertEqual(stale.exception.code, 409)
        page = self.post("/crm/undo", token=second)
        self.assertIn("First", page)
        self.assertNotIn("Second", page)
        with self.assertRaises(HTTPError) as replay:
            self.post("/crm/undo", token=second)
        self.assertEqual(replay.exception.code, 409)

    def test_ticket_restores_previous_assignment(self):
        self.save("/support/assign", id="T-201", category="Technik")
        token = self.save("/support/assign", id="T-201", category="Abrechnung")
        page = self.post("/support/undo", token=token)
        self.assertIn('value="Technik" checked', page)
