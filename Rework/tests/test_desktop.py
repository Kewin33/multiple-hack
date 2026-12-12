import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from Rework import desktop, mcp_server


class CaptureTests(unittest.TestCase):
    def test_capture_is_per_hwnd_and_marks_minimized_or_failed_windows(self):
        windows = [
            {"window_id": 1, "minimized": False},
            {"window_id": 2, "minimized": True},
            {"window_id": 3, "minimized": False},
        ]
        with patch.object(desktop, "list_windows", return_value=windows), \
             patch.object(desktop.ImageGrab, "grab", side_effect=[
                 Image.new("RGB", (20, 10)), OSError("closed")
             ]) as grab:
            frame = desktop.capture_windows()
        self.assertEqual(grab.call_count, 2)
        self.assertEqual(grab.call_args_list[0].kwargs, {"window": 1})
        self.assertEqual(frame.windows[1]["capture_error"], "minimized")
        self.assertEqual(frame.windows[2]["capture_error"], "unavailable")

    def test_enumeration_filters_hidden_and_untitled_windows(self):
        def enumerate_windows(callback, extra):
            for hwnd in (3, 2, 1, 4):
                callback(hwnd, extra)

        with patch("win32gui.EnumWindows", side_effect=enumerate_windows), \
             patch("win32gui.GetWindowText", side_effect=lambda hwnd: "" if hwnd == 4 else "test"), \
             patch("win32gui.IsWindowVisible", side_effect=lambda hwnd: hwnd != 2), \
             patch("win32gui.GetWindowRect", return_value=(0, 0, 200, 100)), \
             patch("win32gui.IsIconic", return_value=False):
            self.assertEqual([w["window_id"] for w in desktop.list_windows()], [1, 3])

    def test_keyboard_hook_preserves_context_and_ignores_injected_keys(self):
        from pynput import keyboard

        history = desktop.KeyHistory()
        with patch.object(keyboard, "Listener") as listener, \
             patch("win32gui.GetForegroundWindow", return_value=42):
            desktop.start_keyboard(history)
            callback = listener.call_args.kwargs["win32_event_filter"]
            callback(0x100, SimpleNamespace(flags=0, vkCode=65, scanCode=30))
            callback(0x101, SimpleNamespace(flags=0, vkCode=65, scanCode=30))
            callback(0x100, SimpleNamespace(flags=0x10, vkCode=66, scanCode=48))
        events = history.drain()["events"]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["window_id"], 42)
        self.assertEqual(events[0]["actor"], "human")
        self.assertEqual(events[1]["kind"], "key_up")
        listener.return_value.start.assert_called_once()
        listener.return_value.wait.assert_called_once()


class ControlTests(unittest.TestCase):
    def test_bad_arguments_are_rejected_before_focus_or_input(self):
        with patch.object(mcp_server, "target_window") as focus:
            cases = [
                (mcp_server.click, (1, -0.1, 0.5)),
                (mcp_server.click, (1, float("nan"), 0.5)),
                (mcp_server.click, (1, 0.5, 0.5, "left", 3)),
                (mcp_server.type_text, (1, "a" * 4001)),
                (mcp_server.press_keys, (1, [])),
                (mcp_server.press_keys, (1, ["invalid-key"])),
                (mcp_server.scroll, (1, 21)),
            ]
            for function, args in cases:
                with self.subTest(function=function.__name__), self.assertRaises(ValueError):
                    function(*args)
            focus.assert_not_called()

    def test_focus_must_succeed_before_typing(self):
        with patch.object(mcp_server, "list_windows", return_value=[{"window_id": 1}]), \
             patch.object(mcp_server.win32gui, "IsIconic", return_value=False), \
             patch.object(mcp_server.win32gui, "GetForegroundWindow", return_value=2), \
             patch.object(mcp_server.win32gui, "SetForegroundWindow"), \
             patch.object(mcp_server.keyboard, "Controller") as controller:
            with self.assertRaises(RuntimeError):
                mcp_server.type_text(1, "must not be typed")
            controller.assert_not_called()

    def test_minimized_window_is_restored_and_focus_checked(self):
        with patch.object(mcp_server, "list_windows", return_value=[{"window_id": 1}]), \
             patch.object(mcp_server.win32gui, "IsIconic", return_value=True), \
             patch.object(mcp_server.win32gui, "ShowWindow") as restore, \
             patch.object(mcp_server.win32gui, "GetForegroundWindow", side_effect=[2, 1]), \
             patch.object(mcp_server.win32gui, "SetForegroundWindow") as focus:
            self.assertEqual(mcp_server.focus_window(1)["status"], "focused")
            restore.assert_called_once()
            focus.assert_called_once_with(1)

    def test_missing_window_is_rejected(self):
        with patch.object(mcp_server, "list_windows", return_value=[]):
            for hwnd in (0, 123):
                with self.assertRaises(ValueError):
                    mcp_server.target_window(hwnd)

    def test_click_coordinates_use_window_not_composite_or_primary_monitor(self):
        with patch.object(mcp_server, "target_window"), \
             patch.object(mcp_server.win32gui, "GetWindowRect", return_value=(-400, 50, 0, 250)), \
             patch.object(mcp_server.mouse, "Controller") as controller:
            mcp_server.click(1, 1, 1, count=2)
            self.assertEqual(controller.return_value.position, (-1, 249))
            controller.return_value.click.assert_called_once_with(mcp_server.mouse.Button.left, 2)

    def test_keys_are_released_when_a_chord_fails_partway(self):
        with patch.object(mcp_server, "target_window"), \
             patch.object(mcp_server.keyboard, "Controller") as controller:
            controller.return_value.press.side_effect = [None, RuntimeError("failed")]
            with self.assertRaises(RuntimeError):
                mcp_server.press_keys(1, ["ctrl", "s"])
            controller.return_value.release.assert_called_once_with(mcp_server.keyboard.Key.ctrl)

    def test_text_chord_and_scroll_reach_controllers(self):
        with patch.object(mcp_server, "target_window"), \
             patch.object(mcp_server.keyboard, "Controller") as keys, \
             patch.object(mcp_server.mouse, "Controller") as pointer, \
             patch.object(mcp_server.win32gui, "GetWindowRect", return_value=(10, 20, 110, 220)):
            self.assertEqual(mcp_server.type_text(1, "synthetic")["status"], "input_sent")
            keys.return_value.type.assert_called_once_with("synthetic")
            mcp_server.press_keys(1, ["ctrl", "s"])
            self.assertEqual(keys.return_value.release.call_count, 2)
            mcp_server.scroll(1, -2, 1)
            self.assertEqual(pointer.return_value.position, (60, 120))
            pointer.return_value.scroll.assert_called_once_with(1, -2)
