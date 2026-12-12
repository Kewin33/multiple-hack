"""Optional Langfuse Cloud export. Never an authority; failures only show as telemetry errors."""

from __future__ import annotations

import threading


class Telemetry:
    def __init__(self, settings):
        self.enabled = bool(settings.langfuse_public_key and settings.langfuse_secret_key)
        self.error: str | None = None if self.enabled else "nicht konfiguriert (LANGFUSE_PUBLIC_KEY/SECRET_KEY fehlen)"
        self.client = None
        self.exported = 0
        if self.enabled:
            try:
                from langfuse import Langfuse
                self.client = Langfuse(public_key=settings.langfuse_public_key,
                                       secret_key=settings.langfuse_secret_key, host=settings.langfuse_base_url)
            except Exception as e:  # pragma: no cover
                self.enabled, self.error = False, f"init: {e}"

    def generation(self, *, name: str, session_id: str, model: str, input, output, usage: dict, metadata: dict):
        """Fire-and-forget export of one model call."""
        if name == "spotlight" or not self.client:
            return None

        def send():
            try:
                from langfuse import propagate_attributes
                with propagate_attributes(session_id=session_id):  # SDK v4/v5: trace attributes
                    with self.client.start_as_current_observation(as_type="generation", name=name, model=model,
                                                                   input=input, metadata=metadata) as gen:
                        gen.update(output=output, usage_details=usage)
                self.exported += 1
            except Exception as e:
                self.error = f"export: {e}"

        threading.Thread(target=send, daemon=True).start()
        return True

    def status(self):
        return {"enabled": self.enabled, "exported": self.exported, "error": self.error}

    def flush(self):
        if self.client:
            try:
                self.client.flush()
            except Exception:
                pass
