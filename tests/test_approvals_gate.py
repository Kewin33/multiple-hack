import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from copilot.approvals.service import Approvals, Gate  # noqa: E402
from copilot.suggestions import SuggestionSettings
from copilot.config import Settings  # noqa: E402
from copilot.memory.workflows import Memory  # noqa: E402
from copilot.storage.db import Store, dumps, now_iso  # noqa: E402

STEPS = [{"op": "type_text", "window": "CRM", "target": {"role": "text_field", "name": "Name"}, "text": "{name}"},
         {"op": "type_text", "window": "CRM", "target": {"role": "text_field", "name": "Firma"}, "text": "{company}"},
         {"op": "click", "window": "CRM", "target": {"role": "button", "name": "Entwurf speichern"}},
         {"op": "verify", "window": "CRM", "expect_text": "Entwurf gespeichert"}]
PARAMS = [{"name": "name", "description": "", "source": "screen"},
          {"name": "company", "description": "", "source": "screen"}]
SOURCE = "Anfrageeingang – A-104 | Jonas Weber | Weber Feinmechanik | A-104"


class FakeCapture:
    last_human_input = 0.0
    last_unknown_input = 0.0
    session_id = "s"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = replace(Settings(), data_dir=Path(self.tmp.name), min_human_episodes=2)
        self.store = Store(self.settings.db_path)
        self.mem = Memory(self.store, self.settings)
        self.epoch = "e1"
        self.ap = Approvals(self.store, self.mem, self.settings, lambda: {"desktop_id": "dt", "epoch": self.epoch})
        for i in range(2):
            self.store.x("INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                         (f"ep{i}", "s", i * 10, i * 10 + 5, "", 1, "human", "[]", "", None, "{}", now_iso()))
        self.wf, self.ver = self.mem.create_version(None, "CRM", {"steps": STEPS, "parameters": PARAMS,
                                                                  "episode_ids": ["ep0", "ep1"]}, "model")

    def tearDown(self):
        self.store.con.close()
        self.tmp.cleanup()

    def propose(self, record="A-104", params=None):
        return self.ap.create("s", self.wf, self.ver, params or {"name": "Jonas Weber", "company": "Weber Feinmechanik"},
                              record, "Anfrageeingang – A-104", SOURCE, "", [], [])


class ProposalTests(Base):
    def test_active_after_two_human_episodes(self):
        self.assertEqual(self.store.one("SELECT status FROM workflows")["status"], "active")

    def test_agent_episode_does_not_count(self):
        self.store.x("INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     ("epa", "s", 50, 55, "", 1, "agent", "[]", "", self.wf, "{}", now_iso()))
        self.assertEqual(self.mem.human_episode_count(self.wf), 2)

    def test_value_must_be_visible_in_source(self):
        pid, st = self.propose(params={"name": "Erfundener Name", "company": "Weber Feinmechanik"})
        self.assertIsNone(pid)
        self.assertTrue(st.startswith("value_not_visible"))

    def test_missing_value_is_explicit(self):
        pid, _ = self.propose(params={"name": "Jonas Weber", "company": ""})
        p = self.ap.get(pid)
        self.assertEqual(p["missing"], ["company"])
        self.assertIn("skip", p["plan"][1])

    def test_duplicate_record(self):
        self.assertIsNotNone(self.propose()[0])
        self.assertEqual(self.propose()[0], None)

    def test_approve_idempotent_and_single_run(self):
        pid, _ = self.propose()
        p = self.ap.get(pid)
        body = (pid, p["revision"], p["version"], p["preview_hash"], "k1")
        c1, r1 = self.ap.approve(*body)
        c2, r2 = self.ap.approve(*body)
        c3, _ = self.ap.approve(pid, p["revision"], p["version"], p["preview_hash"], "k2")
        self.assertEqual((c1, c2, c3), (202, 202, 409))
        self.assertEqual(r1["run_id"], r2["run_id"])
        self.assertEqual(self.store.one("SELECT COUNT(*) c FROM runs")["c"], 1)

    def test_stale_preview_and_epoch(self):
        pid, _ = self.propose()
        p = self.ap.get(pid)
        self.assertEqual(self.ap.approve(pid, p["revision"], p["version"], "other", "k")[0], 409)
        self.epoch = "e2"
        self.assertEqual(self.ap.approve(pid, p["revision"], p["version"], p["preview_hash"], "k3")[1]["code"],
                         "desktop_epoch_changed")

    def test_new_version_invalidates_proposal(self):
        pid, _ = self.propose()
        self.mem.create_version(self.wf, "CRM", {"steps": STEPS, "parameters": PARAMS}, "model")
        self.assertEqual(self.ap.get(pid)["status"], "stale")

    def test_reject_blocks_same_record(self):
        pid, _ = self.propose()
        self.assertEqual(self.ap.dismiss(pid, "reject")[0], 200)
        self.assertEqual(self.propose()[1], "rejected_before")

    def test_no_run_without_approval(self):
        self.propose()
        self.assertEqual(self.store.one("SELECT COUNT(*) c FROM runs")["c"], 0)


class GateTests(Base):
    def setUp(self):
        super().setUp()
        self.cap = FakeCapture()
        self.gate = Gate(self.store, self.cap, self.ap, self.settings)

    def state(self, pid):
        return self.store.one("SELECT notification, held_reason FROM proposals WHERE id=?", (pid,))

    def test_suggestion_timers_and_switch_are_independent(self):
        prefs = SuggestionSettings(self.store, Path(self.tmp.name), 1.5)
        self.gate.suggestions = prefs
        self.cap.last_human_input = time.monotonic() - 2
        pid, _ = self.propose()
        prefs.update({"workflow_idle_s": 20, "autocomplete_idle_s": 0.4, "autocomplete_enabled": True})
        self.gate.tick()
        self.assertEqual(tuple(self.state(pid)), ("held", "user_active"))
        self.assertEqual(prefs.path.read_text(), '{"delay_ms": 400}')
        prefs.update({"autocomplete_enabled": False})
        self.assertEqual(prefs.path.read_text(), '{"delay_ms": 0}')
        self.gate.tick()
        self.assertEqual(tuple(self.state(pid)), ("held", "user_active"))
        prefs.update({"workflow_idle_s": 0.5})
        self.gate.tick()
        self.assertEqual(self.state(pid)["notification"], "notified")
        restored = SuggestionSettings(self.store, Path(self.tmp.name), 1.5)
        self.assertEqual(restored.values, {"workflow_idle_s": 0.5, "autocomplete_idle_s": 0.4,
                                           "autocomplete_enabled": False})

    def test_pause_suspends_both_without_losing_preferences(self):
        prefs = SuggestionSettings(self.store, Path(self.tmp.name), 1.5)
        self.gate.suggestions = prefs
        prefs.update({"autocomplete_enabled": True})
        prefs.paused = self.cap.paused = True
        prefs.publish()
        pid, _ = self.propose()
        self.gate.tick()
        self.assertEqual(self.state(pid)["notification"], "held")
        self.assertEqual(prefs.path.read_text(), '{"delay_ms": 0}')
        prefs.paused = self.cap.paused = False
        prefs.publish()
        self.gate.tick()
        self.assertEqual(self.state(pid)["notification"], "notified")
        self.assertEqual(prefs.path.read_text(), '{"delay_ms": 1500}')

    def test_bad_suggestion_settings_do_not_persist(self):
        prefs = SuggestionSettings(self.store, Path(self.tmp.name), 1.5)
        for invalid in [{}, {"autocomplete_enabled": "false"}, {"workflow_idle_s": True},
                        {"autocomplete_idle_s": 0}, {"workflow_idle_s": 3601}, {"other": 1}]:
            with self.assertRaises(ValueError):
                prefs.update(invalid)
        self.assertTrue(prefs.values["autocomplete_enabled"])

    def test_hold_while_typing_then_notify_once(self):
        pid, _ = self.propose()
        self.cap.last_human_input = time.monotonic()
        self.gate.tick()
        self.assertEqual(tuple(self.state(pid)), ("held", "user_active"))
        self.cap.last_human_input = time.monotonic() - 10
        self.gate.tick()
        self.assertEqual(self.state(pid)["notification"], "notified")
        self.gate.tick()
        n = self.store.one("SELECT COUNT(*) c FROM ui_events WHERE type='proposal.notified'")["c"]
        self.assertEqual(n, 1)

    def test_mid_episode_after_typing(self):
        self.store.x("INSERT INTO actions(id,session_id,seq,t,origin,kind,target,text) VALUES(?,?,?,?,?,?,?,?)",
                     ("a1", "s", 1, time.time(), "human", "type_text", dumps({"role": "text_field"}), "Jo"))
        pid, _ = self.propose()
        self.gate.tick()
        self.assertEqual(self.state(pid)["held_reason"], "mid_episode")

    def test_other_sessions_do_not_count(self):
        self.store.x("INSERT INTO actions(id,session_id,seq,t,origin,kind,target,text) VALUES(?,?,?,?,?,?,?,?)",
                     ("old", "older-session", 99, time.time() - 3600, "human", "type_text", "{}", "Ilka"))
        pid, _ = self.propose()
        self.gate.tick()
        self.assertEqual(self.state(pid)["notification"], "notified")

    def test_only_one_hint_visible(self):
        p1, _ = self.propose()
        self.gate.tick()
        p2, _ = self.ap.create("s", self.wf, self.ver, {"name": "Jonas Weber", "company": "Weber Feinmechanik"},
                               "A-999", "x", SOURCE + " A-999", "", [], [])
        self.gate.tick()
        self.assertEqual(self.state(p1)["notification"], "notified")
        self.assertEqual(tuple(self.state(p2)), ("held", "other_hint_visible"))

    def test_run_active_holds(self):
        pid, _ = self.propose()
        self.store.x("INSERT INTO runs(id,status) VALUES('r','running')")
        self.gate.tick()
        self.assertEqual(self.state(pid)["held_reason"], "run_active")


if __name__ == "__main__":
    unittest.main()
