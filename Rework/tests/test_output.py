import asyncio
import io
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from google.genai import types

from Rework.console import LiveOutput
from Rework.desktop import KeyHistory, compose_windows
from Rework.live import ToolBridge, live_config, send_frames


class OutputTests(unittest.TestCase):
    def test_events_are_flushed_immediately_and_secret_is_redacted(self):
        stream = Mock()
        view = LiveOutput(enabled=True, stream=stream, secrets=["test-secret"])
        view.event("CONNECTED", model="test-secret")
        rendered = "".join(call.args[0] for call in stream.write.call_args_list)
        self.assertIn("CONNECTED", rendered)
        self.assertIn("[redacted]", rendered)
        self.assertNotIn("test-secret", rendered)
        stream.flush.assert_called_once()

    def test_disabled_view_emits_nothing(self):
        stream = io.StringIO()
        LiveOutput(stream=stream).event("FRAME", count=1)
        self.assertEqual(stream.getvalue(), "")

    def test_public_text_and_transcripts_stream_without_thought_parts(self):
        stream = io.StringIO()
        view = LiveOutput(enabled=True, stream=stream)
        view.model_message(types.LiveServerMessage(server_content=types.LiveServerContent(
            model_turn=types.Content(parts=[
                types.Part(text="private-test-marker", thought=True),
                types.Part(text="Public reply"),
            ]),
            turn_complete=True,
        )))
        view.model_message(types.LiveServerMessage(server_content=types.LiveServerContent(
            output_transcription=types.Transcription(text="Spoken reply")
        )))
        self.assertIn("Public reply", stream.getvalue())
        self.assertIn("Spoken reply", stream.getvalue())
        self.assertIn("TURN", stream.getvalue())
        self.assertNotIn("private-test-marker", stream.getvalue())

    def test_transcription_is_requested_only_for_live_view(self):
        self.assertIsNotNone(live_config([], verbose=True).output_audio_transcription)
        self.assertIsNone(live_config([]).output_audio_transcription)


class AsyncOutputTests(unittest.IsolatedAsyncioTestCase):
    async def test_tool_result_is_visible_including_failure(self):
        stream = io.StringIO()
        view = LiveOutput(enabled=True, stream=stream)
        server = SimpleNamespace(call_tool=AsyncMock(return_value=Mock(
            model_dump=lambda **kwargs: {"isError": True, "content": [{"text": "No focus"}]}
        )))
        bridge = ToolBridge(server, {"focus_window"}, KeyHistory(),
                            output=io.StringIO(), view=view)
        await bridge.dispatch(SimpleNamespace(id="1", name="focus_window", args={"window_id": 0}))
        self.assertIn("TOOL", stream.getvalue())
        self.assertIn("RESULT", stream.getvalue())
        self.assertIn("No focus", stream.getvalue())

    async def test_frame_status_is_visible_even_without_a_model_response(self):
        stream = io.StringIO()
        view = LiveOutput(enabled=True, stream=stream)
        queue = asyncio.Queue()
        queue.put_nowait(compose_windows([]))
        history = KeyHistory()
        history.record({"key": "do-not-log-this-key"})
        session = SimpleNamespace(send_realtime_input=AsyncMock())
        task = asyncio.create_task(send_frames(session, queue, history, view=view))
        try:
            for _ in range(20):
                if "FRAME" in stream.getvalue():
                    break
                await asyncio.sleep(0)
            self.assertIn("FRAME", stream.getvalue())
            self.assertIn('"keys": 1', stream.getvalue())
            self.assertNotIn("do-not-log-this-key", stream.getvalue())
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
