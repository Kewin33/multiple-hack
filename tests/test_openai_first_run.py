"""Keyless starter regression tests; no Docker, browser or API is contacted."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


SDK = types.ModuleType("agents")
for name in ("Agent", "ModelSettings", "RunConfig", "Runner", "ToolOutputImage", "function_tool"):
    setattr(SDK, name, Mock())
SPEC = importlib.util.spec_from_file_location(
    "desktop_starter", Path(__file__).resolve().parents[1] / "starter/openai_first_run.py"
)
starter = importlib.util.module_from_spec(SPEC)
with patch.dict(sys.modules, {"agents": SDK}):
    SPEC.loader.exec_module(starter)


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, {}, clear=True))
        self.stack.enter_context(patch.object(Path, "home", return_value=Path("test-home")))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.output = self.stack.enter_context(
            patch.object(starter.subprocess, "check_output", side_effect=self.respond)
        )
        self.command = self.stack.enter_context(patch.object(starter.subprocess, "run"))
        self.browser = self.stack.enter_context(patch.object(starter.webbrowser, "open"))
        self.input = self.stack.enter_context(patch("builtins.input", return_value=""))
        self.stack.enter_context(patch.object(starter.time, "sleep"))
        self.stack.enter_context(patch.object(starter.shutil, "which", return_value="cua"))
        self.agent = self.stack.enter_context(patch.object(starter, "Agent"))
        self.runner = self.stack.enter_context(patch.object(starter, "Runner"))
        self.routed = False

    def respond(self, argv, **kwargs):
        if argv[0] != "docker":
            return "Viewer: http://127.0.0.1:1234/viewer/"
        if argv[1] == "run":
            return b"test-container\n"
        if argv[1] == "port":
            return b"127.0.0.1:1234\n"
        if "click" in argv and argv[-1] == "454":
            self.routed = True
        if "getwindowname" in argv:
            title = "Marble purchase desk"
            if self.routed:
                title += " | P-104 → Vendor review"
            return title.encode()
        if "sh" in argv:
            return b"Marble purchase desk ready"
        return b""

    def assert_stopped(self):
        self.assertEqual(self.output.call_args.args[0], ["docker", "stop", "test-container"])

    def test_desktop_is_interactive_keyless_and_does_not_run_agent_or_replay(self):
        starter.run({"id": "P-104"}, False, False, desktop=True)
        commands = [c.args[0] for c in self.output.call_args_list]
        self.assertIn("127.0.0.1::3211", commands[0])
        chromium = next(c for c in commands if "chromium" in c)
        self.assertNotIn("--kiosk", chromium)
        viewer = next(c for c in commands if "view" in c)
        self.assertNotIn("--view-only", viewer)
        self.assertEqual(viewer[-3:], ["--files", "none", "--no-open"])
        self.assertFalse(any("screenshot" in c or "click" in c for c in commands))
        self.agent.assert_not_called()
        self.runner.run_sync.assert_not_called()
        self.input.assert_called_once()
        self.browser.assert_called_once()
        self.assert_stopped()

    def test_desktop_cleanup_on_interrupt_or_eof(self):
        for error in (KeyboardInterrupt, EOFError):
            with self.subTest(error=error):
                self.input.side_effect = error
                with self.assertRaises(error):
                    starter.run({"id": "P-104"}, False, False, desktop=True)
                self.assert_stopped()

    def test_registration_failure_cleans_up(self):
        self.command.side_effect = RuntimeError("viewer failed")
        with self.assertRaisesRegex(RuntimeError, "viewer failed"):
            starter.run({"id": "P-104"}, False, False, desktop=True)
        self.assert_stopped()

    def test_registration_timeout_is_bounded_and_cleans_up(self):
        self.command.side_effect = starter.subprocess.TimeoutExpired("cua", 60)
        with self.assertRaises(starter.subprocess.TimeoutExpired):
            starter.run({"id": "P-104"}, False, False, desktop=True)
        self.assert_stopped()
        self.assertEqual(self.command.call_args.kwargs.get("timeout"), 60)
        self.browser.assert_not_called()

    def test_link_generation_failure_and_timeout_clean_up(self):
        for error in (
            starter.subprocess.CalledProcessError(1, "cua"),
            starter.subprocess.TimeoutExpired("cua", 60),
        ):
            with self.subTest(error=type(error).__name__):
                def fail_viewer(argv, **kwargs):
                    if argv[0] != "docker":
                        raise error
                    return self.respond(argv, **kwargs)

                self.output.side_effect = fail_viewer
                with self.assertRaises(type(error)):
                    starter.run({"id": "P-104"}, False, False, desktop=True)
                self.assert_stopped()
                viewer_call = next(
                    c for c in reversed(self.output.call_args_list) if "view" in c.args[0]
                )
                self.assertEqual(viewer_call.kwargs.get("timeout"), 60)
                self.browser.assert_not_called()

    def test_live_watch_keeps_kiosk_and_view_only(self):
        starter.run({"id": "P-104"}, True, True)
        commands = [c.args[0] for c in self.output.call_args_list]
        self.assertIn("--kiosk", next(c for c in commands if "chromium" in c))
        self.assertIn("--view-only", next(c for c in commands if "view" in c))
        self.runner.run_sync.assert_called_once()
        self.assert_stopped()

    def test_replay_stays_offline_without_viewer(self):
        starter.run({"id": "P-104"}, False, False)
        self.assertIn("--network", self.output.call_args_list[0].args[0])
        self.browser.assert_not_called()
        self.runner.run_sync.assert_not_called()
        self.assert_stopped()

    def test_cli_rejects_live_without_key_before_container(self):
        with self.assertRaises(SystemExit) as error:
            starter.main(["--live"])
        self.assertEqual(error.exception.code, 2)
        self.output.assert_not_called()

    def test_desktop_live_rejected_even_with_key(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-not-a-real-key"}):
            with self.assertRaises(SystemExit) as error:
                starter.main(["--desktop", "--live"])
        self.assertEqual(error.exception.code, 2)
        self.output.assert_not_called()

    def test_direct_conflicting_modes_rejected_before_container(self):
        with self.assertRaises(ValueError):
            starter.run({"id": "P-104"}, True, False, desktop=True)
        self.output.assert_not_called()

    def test_cli_desktop_dispatches_without_key(self):
        with patch.object(starter, "run") as run:
            starter.main(["--desktop"])
        self.assertEqual(run.call_args.args[1:], (False, False, True))

    def test_cua_discovery_prefers_path_then_windows_then_unix(self):
        self.assertEqual(starter.find_cua_cli(), "cua")
        with patch.object(starter.shutil, "which", return_value=None):
            with patch.dict(os.environ, {"LOCALAPPDATA": "C:/Local"}):
                with patch.object(Path, "is_file", return_value=True):
                    self.assertEqual(
                        starter.find_cua_cli(), str(Path("C:/Local/Programs/cua/bin/cua.exe"))
                    )
                with patch.object(Path, "is_file", return_value=False):
                    self.assertEqual(starter.find_cua_cli(), str(Path.home() / ".local/bin/cua"))
            self.assertEqual(starter.find_cua_cli(), str(Path.home() / ".local/bin/cua"))


if __name__ == "__main__":
    unittest.main()
