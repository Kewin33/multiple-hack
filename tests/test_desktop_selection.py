import unittest
from unittest.mock import patch

from copilot.config import Settings
from copilot.desktop.native import NativeDesktop


class DesktopSelection(unittest.TestCase):
    def test_default_tracks_host(self):
        for platform, expected in (("linux", "native"), ("win32", "docker"), ("darwin", "docker")):
            with self.subTest(platform=platform), patch("copilot.config.sys.platform", platform), \
                    patch("copilot.config._values", return_value={}):
                self.assertEqual(Settings().desktop_kind, expected)
                self.assertEqual(Settings.load().desktop_kind, expected)

    def test_explicit_selection(self):
        with patch("copilot.config.sys.platform", "linux"):
            with patch("copilot.config._values", return_value={"COPILOT_DESKTOP": " Docker "}):
                self.assertEqual(Settings.load().desktop_kind, "docker")
            self.assertEqual(Settings(desktop_kind="native").desktop_kind, "native")
            with self.assertRaises(ValueError):
                Settings(desktop_kind="typo")

    def test_native_requires_x11(self):
        for display, session in (("", "tty"), (":0", "wayland")):
            with patch.dict("os.environ", DISPLAY=display, XDG_SESSION_TYPE=session):
                with self.assertRaisesRegex(RuntimeError, "COPILOT_DESKTOP=docker"):
                    NativeDesktop()
