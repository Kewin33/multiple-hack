import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from copilot.storage.db import Store
from copilot.tasks import Tasks, validate
from copilot.suggestions import SuggestionSettings


class SpotlightTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        store = Store(self.home / "db")
        self.addCleanup(store.con.close)
        self.tasks = Tasks(SimpleNamespace(store=store, desktop=SimpleNamespace(kind="native"), paused=True))

    def wait(self, state):
        for _ in range(200):
            if self.tasks.history()[0]["state"] == state:
                return self.tasks.history()[0]
            time.sleep(.01)
        self.fail(self.tasks.history())

    def test_retry_and_order(self):
        folder = self.home / "test"
        folder.mkdir()
        with patch.dict("os.environ", HOME=str(self.home)):
            tid = self.tasks.plan("mkdir first\nmkdir test\npwd")["id"]
            self.wait("review")
            self.assertFalse((self.home / "first").exists())
            self.tasks.action(tid, "run")
            self.assertEqual(len(self.wait("error")["results"]), 1)
            folder.rmdir()
            self.tasks.action(tid, "run")
            self.assertEqual(self.wait("done")["results"], ["Done", "Done", str(self.home)])
            self.assertTrue(self.tasks.core.paused)
            with self.assertRaises(ValueError):
                self.tasks.action(tid, "run")

    def test_cancel_and_revise(self):
        tid = self.tasks.plan("date")["id"]
        self.wait("review")
        new = self.tasks.plan("pwd")["id"]
        self.wait("review")
        with self.assertRaises(ValueError):
            self.tasks.action(tid, "run")
        self.tasks.action(new, "cancel")
        with self.assertRaises(ValueError):
            self.tasks.action(new, "run")

    def test_restrictions(self):
        for step in ("date; pwd", "mkdir ../outside", "open file:///etc", "open https://a/?token=x"):
            with self.assertRaises(ValueError):
                validate([step])

    def test_settings(self):
        prefs = SuggestionSettings(self.tasks.store, self.home, 1.5)
        self.assertTrue(prefs.values["autocomplete_enabled"])
        keys = dict(spotlight="Alt+Shift+Space", accept="Tab", stop="Escape", undo="Control+Shift+Z", preview="Control+Alt+Space")
        prefs.update({"shortcuts":keys})
        with self.assertRaises(ValueError):
            prefs.update({"shortcuts":dict(keys, preview="Alt+Shift+Space")})

    def test_prompt_revision_and_model_validation(self):
        from unittest.mock import Mock
        model = self.tasks.core.gemini = Mock()
        self.tasks.core.session_id = "session"
        model.call.return_value = [], '["date", "pwd"]', {}
        tid = self.tasks.plan("show date and working directory")["id"]
        self.wait("review")
        model.call.return_value = [], '["date; pwd"]', {}
        self.tasks.plan("combine them", tid)
        self.assertTrue(self.wait("error")["errors"])
        self.assertIn("date", model.call.call_args.kwargs["parts"][0])
        self.assertFalse(self.tasks.history()[0]["steps"])

    def test_retrigger_while_paused(self):
        import json
        prefs = SuggestionSettings(self.tasks.store, self.home, 1.5)
        prefs.paused = True
        prefs.request_completion()
        self.assertEqual(prefs.trigger, 0)
        prefs.paused = False
        prefs.request_completion()
        self.assertEqual(json.loads(prefs.path.read_text())["trigger"], 1)
