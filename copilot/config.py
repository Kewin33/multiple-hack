"""Settings from the root .env (falls back to Rework/.env for GEMINI_API_KEY, as agreed)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def _values() -> dict:
    vals = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    if not vals.get("GEMINI_API_KEY"):  # agreed fallback to the prototype's key
        legacy = dotenv_values(ROOT / "Rework/.env").get("GEMINI_API_KEY")
        if legacy:
            vals["GEMINI_API_KEY"] = legacy
    # Settings may be overridden from the shell; provider keys may not: a global
    # OPENAI_API_KEY (e.g. "ollama" for a local server) must not replace the project key.
    secrets_ = {"GEMINI_API_KEY", "OPENAI_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"}
    for k, v in os.environ.items():
        if not v or not k.startswith(("GEMINI_", "LANGFUSE_", "COPILOT_", "OPENAI_")):
            continue
        if k in secrets_ and vals.get(k):
            continue
        vals[k] = v
    return vals


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(repr=False, default="")
    gemini_model: str = "gemini-3.8-flash"
    openai_api_key: str = field(repr=False, default="")
    openai_model: str = "gpt-6.2-astra"
    openai_reasoning_effort: str = "low"
    model_provider: str = "openai"  # openai | gemini (COPILOT_MODEL_PROVIDER)
    desktop_kind: str = "auto"  # auto | docker | native (COPILOT_DESKTOP)
    langfuse_public_key: str = field(repr=False, default="")
    langfuse_secret_key: str = field(repr=False, default="")
    langfuse_base_url: str = "https://cloud.langfuse.com"
    data_dir: Path = ROOT / "out"
    port: int = 8790
    min_human_episodes: int = 2
    max_images_per_call: int = 6
    analysis_min_interval_s: float = 6.0
    analysis_max_wait_s: float = 25.0
    buffer_retention_s: float = 600.0
    quiet_input_s: float = 3.0

    def __post_init__(self):
        kind = self.desktop_kind.strip().lower() or "auto"
        if kind == "auto":
            kind = "native" if sys.platform == "linux" else "docker"
        if kind not in {"native", "docker"}:
            raise ValueError("COPILOT_DESKTOP must be auto, native or docker")
        object.__setattr__(self, "desktop_kind", kind)

    @classmethod
    def load(cls) -> "Settings":
        v = _values()
        return cls(
            gemini_api_key=(v.get("GEMINI_API_KEY") or "").strip(),
            gemini_model=(v.get("GEMINI_MODEL") or cls.gemini_model).strip(),
            openai_api_key=(v.get("OPENAI_API_KEY") or "").strip(),
            openai_model=(v.get("OPENAI_MODEL") or cls.openai_model).strip(),
            openai_reasoning_effort=(v.get("OPENAI_REASONING_EFFORT") or cls.openai_reasoning_effort).strip(),
            desktop_kind=(v.get("COPILOT_DESKTOP") or cls.desktop_kind).strip().lower(),
            model_provider=(v.get("COPILOT_MODEL_PROVIDER")
                            or ("openai" if v.get("OPENAI_API_KEY") else "gemini")).strip().lower(),
            langfuse_public_key=(v.get("LANGFUSE_PUBLIC_KEY") or "").strip(),
            langfuse_secret_key=(v.get("LANGFUSE_SECRET_KEY") or "").strip(),
            langfuse_base_url=(v.get("LANGFUSE_BASE_URL") or cls.langfuse_base_url).strip(),
            port=int(v.get("COPILOT_PORT") or cls.port),
            min_human_episodes=int(v.get("COPILOT_MIN_HUMAN_EPISODES") or cls.min_human_episodes),
        )

    @property
    def model_name(self) -> str:
        return self.openai_model if self.model_provider == "openai" else self.gemini_model

    @property
    def db_path(self) -> Path:
        return self.data_dir / "copilot.sqlite"

    @property
    def demo_dir(self) -> Path:
        return self.data_dir / "demo"
