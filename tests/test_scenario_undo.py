import re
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
        html = self.post(path, **fields)
        return re.search('name="token" value="([^"]+)"', html).group(1)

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
