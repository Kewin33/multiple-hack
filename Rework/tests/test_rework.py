import asyncio
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image

from Rework.config import Settings
from Rework.desktop import KeyHistory, compose_windows
from Rework.live import ToolBridge, live_config, produce_frames, receive, run_session, send_frames


class SettingsTests(unittest.TestCase):
    def test_explicit_folder_env_wins_over_process_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text('GEMINI_API_KEY="synthetic-key"\n', encoding="utf-8")
            with patch.dict("os.environ", {"GEMINI_API_KEY": "wrong-key"}):
                settings = Settings.load(path)
            self.assertEqual(settings.api_key, "synthetic-key")
            self.assertEqual(settings.model, "gemini-4-live")
            self.assertEqual(settings.interval, 0.5)
            self.assertNotIn("synthetic-key", repr(settings))

    def test_missing_key_and_invalid_interval_fail_before_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            for content in (
                "", "GEMINI_API_KEY=x\nSCREENSHOT_INTERVAL=0",
                "GEMINI_API_KEY=x\nSCREENSHOT_INTERVAL=nan",
                "GEMINI_API_KEY=x\nSCREENSHOT_INTERVAL=inf",
            ):
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    Settings.load(path)


class ObservationTests(unittest.TestCase):
    def test_every_window_is_in_composite_and_mapping(self):
        windows = [
            ({"window_id": 11}, Image.new("RGB", (200, 100), "red")),
            ({"window_id": 22}, Image.new("RGB", (100, 200), "blue")),
            ({"window_id": 33, "capture_error": "minimized"}, None),
        ]
        frame = compose_windows(windows, tile_size=(200, 200))
        with Image.open(io.BytesIO(frame.jpeg)) as image:
            self.assertEqual(image.size, (400, 400))
            self.assertGreater(image.getpixel((20, 20))[0], 240)
            self.assertGreater(image.getpixel((220, 20))[2], 240)
        self.assertEqual([w["window_id"] for w in frame.windows], [11, 22, 33])
        self.assertEqual(frame.windows[1]["image_box"], [200, 0, 300, 200])
        self.assertIsNone(frame.windows[2]["image_box"])

    def test_empty_desktop_has_valid_image(self):
        frame = compose_windows([])
        self.assertEqual(frame.windows, [])
        self.assertTrue(frame.jpeg.startswith(b"\xff\xd8"))

    def test_history_is_bounded_and_reports_loss(self):
        history = KeyHistory(limit=2)
        for key in ("a", "b", "c"):
            history.record({"key": key, "actor": "human"})
        batch = history.drain()
        self.assertEqual([e["key"] for e in batch["events"]], ["b", "c"])
        self.assertEqual(batch["dropped"], 1)
        self.assertEqual(history.drain(), {"events": [], "dropped": 0})

    def test_agent_execution_is_not_recorded_as_human_input(self):
        history = KeyHistory()
        with history.agent_actions():
            history.record({"key": "a", "actor": "human"})
        history.record({"key": "b", "actor": "human"})
        self.assertEqual([e["key"] for e in history.drain()["events"]], ["b"])


class LiveTests(unittest.IsolatedAsyncioTestCase):
    def bridge(self, server=None):
        return ToolBridge(
            server or SimpleNamespace(call_tool=AsyncMock()),
            {"press_keys"}, KeyHistory(), output=io.StringIO(),
        )

    async def test_control_is_routed_to_mcp_with_call_id(self):
        result = SimpleNamespace(
            model_dump=lambda **kwargs: {"isError": False, "content": []}
        )
        server = SimpleNamespace(call_tool=AsyncMock(return_value=result))
        bridge = self.bridge(server)
        call = SimpleNamespace(id="c1", name="press_keys", args={"keys": ["ctrl", "s"]})
        response = await bridge.dispatch(call)
        server.call_tool.assert_awaited_once_with("press_keys", {"keys": ["ctrl", "s"]})
        self.assertEqual(response.id, "c1")
        self.assertEqual(response.name, "press_keys")
        self.assertFalse(response.response["result"]["isError"])
        self.assertEqual(json.loads(bridge.output.getvalue())["type"], "control")

    async def test_unknown_tool_is_not_executed(self):
        bridge = self.bridge()
        response = await bridge.dispatch(SimpleNamespace(id="x", name="shell", args={}))
        bridge.server.call_tool.assert_not_awaited()
        self.assertIn("error", response.response)

    async def test_failure_is_returned_without_retry(self):
        server = SimpleNamespace(call_tool=AsyncMock(side_effect=RuntimeError("failed")))
        bridge = self.bridge(server)
        response = await bridge.dispatch(SimpleNamespace(id="x", name="press_keys", args={}))
        self.assertIn("error", response.response)
        self.assertEqual(server.call_tool.await_count, 1)
        bridge.history.record({"key": "z"})
        self.assertEqual(len(bridge.history.drain()["events"]), 1)

    async def test_duplicate_and_cancelled_calls_do_not_execute(self):
        server = SimpleNamespace(call_tool=AsyncMock(return_value=Mock(
            model_dump=lambda **kwargs: {"isError": False}
        )))
        bridge = self.bridge(server)
        call = SimpleNamespace(id="x", name="press_keys", args={})
        await bridge.dispatch(call)
        self.assertIsNone(await bridge.dispatch(call))
        bridge.cancelled.add("y")
        self.assertIsNone(await bridge.dispatch(SimpleNamespace(id="y", name="press_keys", args={})))
        self.assertEqual(server.call_tool.await_count, 1)

    async def test_quiet_model_turn_produces_no_output_and_keeps_receiving(self):
        turns = 0

        async def messages():
            nonlocal turns
            turns += 1
            if turns == 2:
                raise RuntimeError("end-test")
            yield SimpleNamespace(tool_call=None, tool_call_cancellation=None,
                                  text="keep quiet", go_away=None)

        bridge = self.bridge()
        session = SimpleNamespace(receive=messages)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            with self.assertRaisesRegex(RuntimeError, "end-test"):
                await receive(session, bridge)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(bridge.output.getvalue(), "")
        self.assertEqual(turns, 2)

    async def test_frame_and_key_context_sent_without_waiting_for_model(self):
        queue = asyncio.Queue(maxsize=1)
        frame = compose_windows([({"window_id": 1}, Image.new("RGB", (5, 5)))])
        queue.put_nowait(frame)
        history = KeyHistory()
        history.record({"key": "a", "actor": "human"})
        session = SimpleNamespace(send_realtime_input=AsyncMock())
        task = asyncio.create_task(send_frames(session, queue, history))
        for _ in range(20):
            if session.send_realtime_input.await_count >= 2:
                break
            await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        calls = session.send_realtime_input.call_args_list
        self.assertEqual(calls[0].kwargs["video"].mime_type, "image/jpeg")
        context = json.loads(calls[1].kwargs["text"])
        self.assertEqual(context["keystrokes"]["events"][0]["key"], "a")
        self.assertEqual(context["windows"][0]["window_id"], 1)

    async def test_failed_tool_reply_stops_receiver_even_if_model_is_idle(self):
        async def messages():
            yield SimpleNamespace(
                tool_call=SimpleNamespace(function_calls=[
                    SimpleNamespace(id="x", name="press_keys", args={})
                ]), tool_call_cancellation=None, go_away=None,
            )
            await asyncio.Event().wait()

        bridge = self.bridge()
        bridge.server.call_tool.return_value = Mock(model_dump=lambda **kwargs: {})
        session = SimpleNamespace(
            receive=messages,
            send_tool_response=AsyncMock(side_effect=RuntimeError("reply-failed")),
        )
        with self.assertRaisesRegex(RuntimeError, "reply-failed"):
            await asyncio.wait_for(receive(session, bridge), timeout=0.5)

    async def test_slow_consumer_gets_latest_frame(self):
        queue = asyncio.Queue(maxsize=1)
        capture = Mock(side_effect=["old", "new", RuntimeError("end-test")])
        with self.assertRaisesRegex(RuntimeError, "end-test"):
            await produce_frames(queue, 0.001, capture=capture)
        self.assertEqual(queue.get_nowait(), "new")

    async def test_duration_cancels_stream_tasks(self):
        cancelled = []

        async def forever(*args):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(True)

        with patch("Rework.live.produce_frames", forever), \
             patch("Rework.live.send_frames", forever), \
             patch("Rework.live.receive", forever):
            await run_session(None, None, None, 0.5, duration=0.01)
        self.assertEqual(len(cancelled), 3)

    def test_real_mcp_schema_can_be_registered_with_gemini(self):
        from mcp.types import Tool
        tool = Tool(name="focus_window", description="Focus",
                    input_schema={"type": "object", "properties": {
                        "window_id": {"type": "integer"}
                    }, "required": ["window_id"]})
        config = live_config([tool])
        declaration = config.tools[0].function_declarations[0]
        self.assertEqual(declaration.parameters_json_schema["required"], ["window_id"])
        self.assertEqual(config.response_modalities, ["AUDIO"])


if __name__ == "__main__":
    unittest.main()
