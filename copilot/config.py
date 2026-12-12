"""Settings from the root .env (falls back to Rework/.env for GEMINI_API_KEY, as agreed)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def _values() -> dict:
    vals = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    if not vals.get("GEMINI_API_KEY"):
        legacy = dotenv_values(ROOT / "Rework/.env").get("GEMINI_API_KEY")
        if legacy:
            vals["GEMINI_API_KEY"] = legacy
    vals.update({k: v for k, v in os.environ.items() if k.startswith(("GEMINI_", "LANGFUSE_", "COPILOT_")) and v})
    return vals


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(repr=False, default="")
    gemini_model: str = "gemini-3.8-flash"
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

    @classmethod
    def load(cls) -> "Settings":
        v = _values()
        return cls(
            gemini_api_key=(v.get("GEMINI_API_KEY") or "").strip(),
            gemini_model=(v.get("GEMINI_MODEL") or cls.gemini_model).strip(),
            langfuse_public_key=(v.get("LANGFUSE_PUBLIC_KEY") or "").strip(),
            langfuse_secret_key=(v.get("LANGFUSE_SECRET_KEY") or "").strip(),
            langfuse_base_url=(v.get("LANGFUSE_BASE_URL") or cls.langfuse_base_url).strip(),
            port=int(v.get("COPILOT_PORT") or cls.port),
            min_human_episodes=int(v.get("COPILOT_MIN_HUMAN_EPISODES") or cls.min_human_episodes),
        )

    @property
    def db_path(self) -> Path:
        return self.data_dir / "copilot.sqlite"

    @property
    def demo_dir(self) -> Path:
        return self.data_dir / "demo"
