"""Stateless OpenAI Responses API calls with function tools; same interface as GeminiClient."""

from __future__ import annotations

import base64
import time

from openai import OpenAI


def _to_openai_schema(s):
    """Gemini-style schema dict -> JSON Schema (they are already compatible; drop nothing)."""
    if isinstance(s, dict):
        return {k: _to_openai_schema(v) for k, v in s.items()}
    if isinstance(s, list):
        return [_to_openai_schema(v) for v in s]
    return s


class OpenAIClient:
    provider = "openai"

    def __init__(self, settings, telemetry):
        self.settings = settings
        self.telemetry = telemetry
        # explicit endpoint: a shell-wide OPENAI_BASE_URL (e.g. local Ollama) must not redirect the copilot
        self.client = (OpenAI(api_key=settings.openai_api_key, base_url="https://api.openai.com/v1")
                       if settings.openai_api_key else None)
        self.calls = 0
        self.errors = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.last_error: str | None = None if self.client else "OPENAI_API_KEY fehlt"

    @property
    def model(self):
        return self.settings.openai_model

    def call(self, *, name: str, session_id: str, system: str, parts: list, tools: list[dict] | None = None,
             json_schema: dict | None = None, metadata: dict | None = None, timeout_s: float = 90):
        if not self.client:
            raise RuntimeError("OPENAI_API_KEY fehlt")
        content = []
        for p in parts:
            if isinstance(p, bytes):
                content.append({"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(p).decode()})
            else:
                content.append({"type": "input_text", "text": p})
        kw = {}
        if tools:
            kw["tools"] = [{"type": "function", "name": t["name"], "description": t["description"],
                            "parameters": _to_openai_schema(t["parameters"]), "strict": False} for t in tools]
            kw["tool_choice"] = "auto"
        if self.settings.openai_reasoning_effort:
            kw["reasoning"] = {"effort": self.settings.openai_reasoning_effort}
        t0 = time.time()
        self.calls += 1
        resp, delay = None, 2.0
        for attempt in range(4):
            try:
                resp = self.client.responses.create(model=self.model, instructions=system,
                                                    input=[{"role": "user", "content": content}],
                                                    timeout=timeout_s, store=False, **kw)
                break
            except Exception as e:
                msg = str(e)
                self.errors += 1
                self.last_error = msg[:300]
                transient = any(k in msg for k in ("429", "500", "502", "503", "overloaded", "timeout", "Timeout"))
                if not transient or attempt == 3:
                    raise
                time.sleep(delay)
                delay *= 2
        self.last_error = None
        import json
        calls, texts = [], []
        for o in resp.output or []:
            if o.type == "function_call":
                try:
                    args = json.loads(o.arguments or "{}")
                except ValueError:
                    args = {"_invalid_json": o.arguments}
                calls.append({"name": o.name, "args": args})
            elif o.type == "message":
                for c in o.content or []:
                    if getattr(c, "type", "") == "output_text":
                        texts.append(c.text)
        u = resp.usage
        usage = {"input": getattr(u, "input_tokens", None), "output": getattr(u, "output_tokens", None),
                 "total": getattr(u, "total_tokens", None), "duration_s": round(time.time() - t0, 2)}
        self.input_tokens += usage["input"] or 0
        self.output_tokens += usage["output"] or 0
        text = "\n".join(texts).strip()
        self.telemetry.generation(name=name, session_id=session_id, model=self.model,
                                  input=[p if isinstance(p, str) else "<image/png>" for p in parts],
                                  output={"calls": calls, "text": text[:4000]},
                                  usage={"input": usage["input"] or 0, "output": usage["output"] or 0},
                                  metadata=metadata or {})
        return calls, text, usage

    def status(self):
        return {"provider": "openai", "model": self.model, "configured": bool(self.client), "calls": self.calls,
                "errors": self.errors, "input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
                "last_error": self.last_error}
