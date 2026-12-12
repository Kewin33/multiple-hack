import math
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    model: str = "gemini-4-live"
    interval: float = 0.5

    @classmethod
    def load(cls, path: Path = ROOT / ".env") -> "Settings":
        # Deliberately do not search parent folders or use a different API key.
        values = dotenv_values(path, interpolate=False)
        key = (values.get("GEMINI_API_KEY") or "").strip()
        if not key:
            raise ValueError(f"GEMINI_API_KEY is missing in {path}")
        model = (values.get("GEMINI_LIVE_MODEL") or "gemini-4-live").strip()
        interval = float(values.get("SCREENSHOT_INTERVAL") or "0.5")
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("SCREENSHOT_INTERVAL must be finite and positive")
        return cls(key, model, interval)
