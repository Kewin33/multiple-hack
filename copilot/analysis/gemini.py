"""Stateless Gemini calls (standard API, function calling). No Live session, no audio."""

from __future__ import annotations

import time

from google import genai
from google.genai import types


class GeminiClient:
    provider = "gemini"

    @property
    def model(self):
        return self.settings.gemini_model
    def __init__(self, settings, telemetry):
        self.settings = settings
        self.telemetry = telemetry
        self.client = genai.Client(api_key=settings.gemini_api_key) if settings.gemini_api_key else None
        self.calls = 0
        self.errors = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.last_error: str | None = None if self.client else "GEMINI_API_KEY fehlt"

    def call(self, *, name: str, session_id: str, system: str, parts: list, tools: list[dict] | None = None,
             json_schema: dict | None = None, metadata: dict | None = None, timeout_s: float = 90):
        """Return (function_calls, text, usage). Raises on failure (caller marks the window unanalyzed)."""
        if not self.client:
            raise RuntimeError("GEMINI_API_KEY fehlt")
        cfg = {"system_instruction": system, "temperature": 0.2,
               "http_options": types.HttpOptions(timeout=int(timeout_s * 1000))}
        if tools:
            cfg["tools"] = [types.Tool(function_declarations=[types.FunctionDeclaration(**t) for t in tools])]
            cfg["tool_config"] = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="AUTO"))
        if json_schema:
            cfg["response_mime_type"] = "application/json"
            cfg["response_schema"] = json_schema
        contents = []
        for p in parts:
            if isinstance(p, bytes):
                contents.append(types.Part.from_bytes(data=p, mime_type="image/png"))
            else:
                contents.append(types.Part.from_text(text=p))
        t0 = time.time()
        self.calls += 1
        resp, delay = None, 2.0
        for attempt in range(4):  # transient overload: retry the same window, never a different provider
            try:
                resp = self.client.models.generate_content(model=self.settings.gemini_model, contents=contents,
                                                           config=types.GenerateContentConfig(**cfg))
                break
            except Exception as e:
                msg = str(e)
                transient = any(k in msg for k in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "500", "timed out"))
                self.errors += 1
                self.last_error = msg[:300]
                if not transient or attempt == 3:
                    raise
                time.sleep(delay)
                delay *= 2
        self.last_error = None
        um = resp.usage_metadata
        usage = {"input": getattr(um, "prompt_token_count", None), "output": getattr(um, "candidates_token_count", None),
                 "total": getattr(um, "total_token_count", None), "duration_s": round(time.time() - t0, 2)}
        self.input_tokens += usage["input"] or 0
        self.output_tokens += usage["output"] or 0
        calls, texts = [], []
        for cand in resp.candidates or []:
            for part in (cand.content.parts if cand.content else []) or []:
                if part.function_call:
                    calls.append({"name": part.function_call.name, "args": _plain(part.function_call.args)})
                elif part.text and not getattr(part, "thought", False):
                    texts.append(part.text)
        text = "\n".join(texts).strip()
        self.telemetry.generation(name=name, session_id=session_id, model=self.settings.gemini_model,
                                  input=[p if isinstance(p, str) else "<image/png>" for p in parts],
                                  output={"calls": calls, "text": text[:4000]},
                                  usage={"input": usage["input"] or 0, "output": usage["output"] or 0},
                                  metadata=metadata or {})
        return calls, text, usage

    def status(self):
        return {"provider": "gemini", "model": self.settings.gemini_model, "configured": bool(self.client), "calls": self.calls,
                "errors": self.errors, "input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
                "last_error": self.last_error}


def _plain(v):
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if hasattr(v, "items"):
        return {k: _plain(x) for k, x in v.items()}
    return v
