import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guest/recorder"))
from provenance import Provenance  # noqa: E402


def key(t, k):
    return {"type": t, "key": k}


def btn(t, x, y):
    return {"type": t, "x": x, "y": y, "button": 1}


class ProvenanceTest(unittest.TestCase):
    def setUp(self):
        self.p = Provenance()

    def cls(self, ev, now):
        return self.p.classify(ev, now)[0]

    def test_no_dispatch_is_human(self):
        self.assertEqual(self.cls(btn("button_press", 10, 10), 0), "human")

    def test_agent_click_and_human_click_elsewhere(self):
        self.p.marker({"token": "a", "phase": "begin", "op": "click", "x": 100, "y": 50}, 0)
        self.assertEqual(self.cls({"type": "pointer_move", "x": 100, "y": 50}, 0.01), "agent")
        self.assertEqual(self.cls(btn("button_press", 100, 50), 0.02), "agent")
        self.assertEqual(self.cls(btn("button_press", 400, 300), 0.03), "human")
        self.assertEqual(self.cls({"type": "pointer_move", "x": 400, "y": 300}, 0.03), "human")
        self.assertEqual(self.cls(btn("button_release", 100, 50), 0.04), "agent")

    def test_second_click_same_spot_is_human(self):
        self.p.marker({"token": "a", "phase": "begin", "op": "click", "x": 100, "y": 50}, 0)
        self.cls(btn("button_press", 100, 50), 0.01)
        self.cls(btn("button_release", 100, 50), 0.02)
        self.assertEqual(self.cls(btn("button_press", 100, 50), 0.03), "human")

    def test_type_late_keys_after_end_marker(self):
        self.p.marker({"token": "t", "phase": "begin", "op": "type", "text": "Ab"}, 0)
        self.p.marker({"token": "t", "phase": "end"}, 0.05)  # cua returned early
        seq = [key("key_press", "Shift_L"), key("key_press", "a"), key("key_release", "a"),
               key("key_release", "Shift_L"), key("key_press", "b"), key("key_release", "b")]
        for i, ev in enumerate(seq):
            self.assertEqual(self.p.classify(ev, 0.1 + i * 0.05)[:3:2], ("agent", "t"))
        # window is complete: the next b is a person
        self.assertEqual(self.cls(key("key_press", "b"), 0.5), "human")

    def test_human_key_during_agent_typing(self):
        self.p.marker({"token": "t", "phase": "begin", "op": "type", "text": "abc"}, 0)
        self.assertEqual(self.cls(key("key_press", "a"), 0.01), "agent")
        self.assertEqual(self.cls(key("key_press", "x"), 0.02), "human")
        self.assertEqual(self.cls(key("key_release", "x"), 0.03), "human")
        self.assertEqual(self.cls(key("key_press", "b"), 0.04), "agent")

    def test_window_expires_after_quiet(self):
        self.p.marker({"token": "t", "phase": "begin", "op": "type", "text": "abc"}, 0)
        self.p.marker({"token": "t", "phase": "end"}, 0.1)
        self.assertEqual(self.cls(key("key_press", "a"), 2.0), "human")

    def test_hotkey(self):
        self.p.marker({"token": "h", "phase": "begin", "op": "hotkey", "text": "ctrl+s"}, 0)
        self.assertEqual(self.cls(key("key_press", "Control_L"), 0.01), "agent")
        self.assertEqual(self.cls(key("key_press", "s"), 0.02), "agent")
        self.assertEqual(self.cls(key("key_press", "q"), 0.03), "human")

    def test_two_plausible_windows_unknown(self):
        self.p.marker({"token": "a", "phase": "begin", "op": "key", "text": "enter"}, 0)
        self.p.marker({"token": "b", "phase": "begin", "op": "key", "text": "enter"}, 0)
        self.assertEqual(self.cls(key("key_press", "Return"), 0.01), "unknown")


if __name__ == "__main__":
    unittest.main()
