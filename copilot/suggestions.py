"""Persistent suggestion preferences and the small public guest configuration."""
import json
import os
import re
import tempfile
import threading

from copilot.storage.db import dumps


class SuggestionSettings:
    def __init__(self, store, demo_dir, workflow_idle_s):
        self.store = store
        self.path = demo_dir / "autocomplete.json"
        self.lock = threading.RLock()
        self.paused = False
        self.trigger = 0
        self.values = {"workflow_idle_s": workflow_idle_s,
                       "autocomplete_idle_s": 1.5, "autocomplete_enabled": True}
        saved = store.one("SELECT value FROM meta WHERE key='suggestions'")
        if saved:
            self.values.update(json.loads(saved["value"]))
        self.publish()
        store.listeners.append(self._event)

    def _event(self, event):
        if event["event"] == "run.updated":
            self.publish()

    def request_completion(self):
        with self.lock:
            if not self.paused and self.values["autocomplete_enabled"]:
                self.trigger += 1
                self.publish()

    def publish(self):
        # Only send public shortcut and delay settings to the browser. Never mount the host DB.
        with self.lock:
            running = self.store.one("SELECT 1 FROM runs WHERE status IN ('queued','running','verifying')")
            enabled = self.values["autocomplete_enabled"] and not self.paused and not running
            delay = round(self.values["autocomplete_idle_s"] * 1000) if enabled else 0
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False) as f:
                public = {"delay_ms": delay}
                if "shortcuts" in self.values:
                    public["shortcuts"] = self.values["shortcuts"]
                if self.trigger:
                    public["trigger"] = self.trigger
                json.dump(public, f)
            os.replace(f.name, self.path)

    def update(self, changes):
        if not isinstance(changes, dict) or not changes or changes.keys() - self.values.keys() - {"shortcuts"}:
            raise ValueError("Unknown or missing preference")
        for name, value in changes.items():
            if name == "shortcuts":
                if not isinstance(value, dict) or set(value) != {"spotlight","preview","accept","undo","stop"}:
                    raise ValueError("Missing shortcut")
                for key, combo in value.items():
                    if (key, combo) in (("accept","Tab"), ("stop","Escape")):
                        continue
                    if not isinstance(combo, str) or not re.fullmatch(r"(?=Control|Alt)(Control[+])?(Alt[+])?(Shift[+])?([A-Z0-9]|Space)", combo):
                        raise ValueError("Use Ctrl or Alt with a letter, digit or Space")
                if len(set(value.values())) != len(value):
                    raise ValueError("Choose distinct shortcuts")
            elif name == "autocomplete_enabled":
                if type(value) is not bool:
                    raise ValueError("Autocomplete must be on or off")
            elif type(value) not in (int, float) or not 0.1 <= value <= 3600 or round(value, 1) != value:
                raise ValueError("Delays must be 0.1–3600 seconds in 0.1-second steps")
        with self.lock:
            values = {**self.values, **changes}
            self.store.x("INSERT OR REPLACE INTO meta(key,value) VALUES('suggestions',?)", (dumps(values),))
            self.values = values
            self.publish()
        self.store.volatile("suggestions.changed", values)
        return values
