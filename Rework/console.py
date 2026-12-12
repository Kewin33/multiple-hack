"""Flushed, timestamped terminal events for the optional live view."""

import json
import sys
from datetime import datetime


class LiveOutput:
    def __init__(self, enabled=False, stream=None, secrets=()):
        self.enabled = enabled
        self.stream = stream if stream is not None else sys.stderr
        self.secrets = tuple(secret for secret in secrets if secret)

    def event(self, event_name, **details):
        if not self.enabled:
            return
        payload = json.dumps(details, ensure_ascii=True)
        for secret in self.secrets:
            payload = payload.replace(secret, "[redacted]")
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        print(f"[{timestamp}] {event_name:10} {payload}", file=self.stream, flush=True)

    def model_message(self, message):
        if not self.enabled:
            return
        content = getattr(message, "server_content", None)
        if content is None:
            return
        transcript = content.output_transcription
        if transcript and transcript.text:
            self.event("MODEL", text=transcript.text)
        if content.model_turn:
            for part in content.model_turn.parts or []:
                # Only public response text belongs in the terminal.
                if part.text and not part.thought:
                    self.event("MODEL", text=part.text)
        if content.interrupted:
            self.event("TURN", status="interrupted")
        elif content.turn_complete:
            self.event("TURN", status="complete")
