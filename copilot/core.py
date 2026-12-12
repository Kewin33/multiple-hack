"""Wires desktop, capture, observer, gate, approvals and executor into one host process."""

from __future__ import annotations

import secrets
import shutil
import subprocess
import threading
import time

from copilot.analysis.gemini import GeminiClient
from copilot.analysis.observer import Observer
from copilot.approvals.service import Approvals, Gate
from copilot.capture.pipeline import Capture
from copilot.config import Settings
from copilot.desktop.session import IMAGE, RESOLUTION, DesktopSession
from copilot.execution.executor import Executor
from copilot.memory.workflows import Memory
from copilot.storage.db import Store, dumps, new_id, now_iso
from copilot.suggestions import SuggestionSettings
from copilot.semantic import ScreenMemory
from copilot.telemetry.langfuse_adapter import Telemetry

DEMO_URL = "http://127.0.0.1:8080"
MEMORY_TABLES = ("actions", "events", "artifacts", "model_decisions", "analysis_calls", "retention_items", "episodes",
                 "episode_events", "workflows", "workflow_versions", "workflow_evidence", "intent_questions", "proposals",
                 "approvals", "runs", "run_steps", "suppressions", "ui_events")


class Core:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.load()
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.settings.demo_dir.mkdir(parents=True, exist_ok=True)
        self.store = Store(self.settings.db_path)
        self.suggestions = SuggestionSettings(self.store, self.settings.demo_dir, self.settings.quiet_input_s)
        self.telemetry = Telemetry(self.settings)
        if self.settings.model_provider == "openai":
            from copilot.analysis.openai_client import OpenAIClient
            self.gemini = OpenAIClient(self.settings, self.telemetry)  # attribute name kept: "the model client"
        else:
            self.gemini = GeminiClient(self.settings, self.telemetry)
        self.memory = Memory(self.store, self.settings)
        self.bootstrap_code = secrets.token_urlsafe(18)
        self.desktop: DesktopSession | None = None
        self.capture: Capture | None = None
        self.session_id: str | None = None
        self.desktop_id: str | None = None
        self.viewer_url: str | None = None
        self.started_at = time.time()
        self.paused = False
        self._threads = []

    def desktop_info(self):
        return {"desktop_id": self.desktop_id, "epoch": self.desktop.epoch if self.desktop else None}

    # -- lifecycle
    def start(self, open_viewer: bool = True, scenario: str = "a"):
        self._recover_after_restart()
        cls = DesktopSession
        if self.settings.desktop_kind == "native":
            from copilot.desktop.native import NativeDesktop as cls
        self.desktop = cls(on_event=lambda e: self.capture and self.capture.on_event(e),
                           demo_dir=self.settings.demo_dir)
        self.capture = Capture(self.store, self.desktop, self.settings, self.telemetry)
        self.desktop.start()
        self.desktop_id = new_id("dt")
        self.session_id = new_id("ses")
        with self.store.tx():
            self.store.x("UPDATE desktop_instances SET status='ended', ended_at=? WHERE status='running'", (now_iso(),))
            self.store.x("INSERT INTO desktop_instances VALUES(?,?,?,?,?,?,?,?,?,?)",
                         (self.desktop_id, self.desktop.box,
                          IMAGE.split("@")[-1] if self.desktop.kind == "docker" else "native-x11", self.desktop.epoch,
                          getattr(self.desktop, "display", ":1"), self.desktop.resolution[0], self.desktop.resolution[1], now_iso(), None, "running"))
            self.store.x("UPDATE sessions SET status='ended', ended_at=? WHERE status='observing'", (now_iso(),))
            self.store.x("INSERT INTO sessions(id,desktop_id,started_at,status,model,config) VALUES(?,?,?,?,?,?)",
                         (self.session_id, self.desktop_id, now_iso(), "observing", self.settings.model_name,
                          dumps({"min_human_episodes": self.settings.min_human_episodes})))
        self.approvals = Approvals(self.store, self.memory, self.settings, self.desktop_info)
        self.approvals.mark_stale_for_epoch(self.desktop.epoch)  # new container: old previews are invalid
        self.capture.start(self.session_id)
        self.observer = Observer(self.store, self.settings, self.gemini, self.memory, self.approvals, self.desktop,
                                 self.capture)
        self.gate = Gate(self.store, self.capture, self.approvals, self.settings, notifier=self.notify,
                         suggestions=self.suggestions)
        self.executor = Executor(self.store, self.desktop, self.capture, self.desktop_info)
        self.semantic = ScreenMemory(self)
        self.semantic.start()
        self.open_scenario(scenario)
        self.observer.start(self.session_id)
        for fn in (self.gate.loop, self.executor.loop, self._gc_loop):
            t = threading.Thread(target=fn, daemon=True)
            t.start()
            self._threads.append(t)
        if open_viewer:
            self.viewer_url = self.desktop.open_viewer() or None
        return self

    def _recover_after_restart(self):
        with self.store.tx():
            for r in self.store.q("SELECT id FROM runs WHERE status IN ('queued','running','verifying')"):
                self.store.x("UPDATE runs SET status='unverified', error='Backend-Neustart: Ergebnis unbestätigt' WHERE id=?",
                             (r["id"],))
            self.store.x("UPDATE run_steps SET status='unverified' WHERE status IN ('pending','dispatched','input_sent')")

    def stop(self):
        # stop agent actions first, then recording, flush, then our own container
        if hasattr(self, "semantic"):
            self.semantic.close()
        if hasattr(self, "executor"):
            self.executor.stop_flag.set()
            self.gate.stop_flag.set()
            self.observer.stop_flag.set()
        if self.capture:
            self.capture.stop()
        with self.store.tx():
            self.store.x("UPDATE sessions SET status='ended', ended_at=? WHERE id=?", (now_iso(), self.session_id))
            self.store.x("UPDATE desktop_instances SET status='ended', ended_at=? WHERE id=?", (now_iso(), self.desktop_id))
        self.telemetry.flush()
        if self.desktop:
            self.desktop.stop()

    def _gc_loop(self):
        while True:
            try:
                self.memory.gc()
            except Exception:
                pass
            time.sleep(30)

    # -- control
    def pause(self, on: bool):
        self.paused = on
        self.capture.paused = on
        self.observer.paused = on
        self.suggestions.paused = on
        self.suggestions.publish()
        if on and self.executor.current:
            self.executor.cancel(self.executor.current)
        self.store.ui_event("capture.status", self.session_id, {"paused": on})

    def notify(self, text: str):
        """Dezenter Hinweis im Linux-Desktop (best effort); the dashboard banner works regardless."""
        try:
            self.desktop.guest("sh", "-c", "command -v notify-send >/dev/null && DISPLAY=:1 "
                               "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/cua-desktop/bus notify-send -t 8000 "
                               f"'Workflow Copilot' {shlex_quote(text)} || true", user="cua", timeout=10)
        except Exception:
            pass

    def open_scenario(self, which: str):
        d = self.desktop
        url = getattr(d, "demo_url", DEMO_URL)
        if which == "a":
            if not d.raise_window("Anfrageeingang"):
                d.open_chromium(f"{url}/inbox", app=True)
                d.place_window("Anfrageeingang", 0, 0, 600, 720)
            if not d.raise_window("CRM"):
                d.open_chromium(f"{url}/crm", app=True)
                d.place_window("CRM", 600, 0, 600, 720)
        else:
            if not d.raise_window("Support Desk"):
                d.open_chromium(f"{url}/support", app=True)
                d.place_window("Support Desk", 0, 0, 1200, 720)

    def demo_control(self, action: str):
        if action in ("open-a", "open-b"):
            self.open_scenario(action[-1])
            return {"ok": True}
        if action == "reset-demo":
            self.desktop.harness("/__harness/reset", "POST")
            self.desktop.guest("sh", "-c", "pkill -f '[c]opilot-profile' || true")
            time.sleep(1.5)
            self.open_scenario("a")
            return {"ok": True, "note": "Demo-Daten zurückgesetzt; Gedächtnis unverändert"}
        if action == "reset-memory":
            with self.store.tx():
                for t in MEMORY_TABLES:
                    if t not in ("events", "actions", "artifacts", "ui_events"):
                        self.store.x(f"DELETE FROM {t}")
            for sub in ("artifacts",):
                p = self.settings.data_dir / sub
                shutil.rmtree(p, ignore_errors=True)
                p.mkdir(exist_ok=True)
            self.store.x("UPDATE artifacts SET retention='pending', availability='deleted' WHERE retention='retained'")
            self.store.ui_event("memory.reset", "", {})
            return {"ok": True, "note": "Gedächtnis zurückgesetzt; Demo-Daten unverändert"}
        return {"ok": False}

    def status(self):
        rec_alive = bool(self.desktop and self.desktop._rec and self.desktop._rec.poll() is None)
        run = self.store.one("SELECT id,status FROM runs WHERE status IN ('queued','running','verifying') LIMIT 1")
        store_bytes = sum(p.stat().st_size for p in (self.settings.data_dir / "artifacts").glob("*") if p.is_file())
        pend_bytes = sum(p.stat().st_size for p in (self.settings.data_dir / "pending").glob("*") if p.is_file())
        return {
            "session_id": self.session_id,
            "desktop": {"desktop_id": self.desktop_id, "epoch": self.desktop.epoch if self.desktop else None,
                        "kind": self.desktop.kind if self.desktop else None,
                        "container": (self.desktop.box or "")[:12] if self.desktop else None,
                        "resolution": "x".join(map(str, self.desktop.resolution)) if self.desktop else None,
                        "image": IMAGE.split("@")[-1][:19] if self.desktop and self.desktop.kind == "docker" else "native-x11"},
            "viewer": {"open": bool(self.viewer_url), "url": self.viewer_url},
            "recorder": {"alive": rec_alive, **(self.capture.status() if self.capture else {})},
            "model": self.gemini.status(),
            "observer": self.observer.status() if hasattr(self, "observer") else {},
            "executor": {"current_run": dict(run) if run else None},
            "telemetry": self.telemetry.status(),
            "storage": {"retained_bytes": store_bytes, "pending_bytes": pend_bytes},
            "paused": self.paused,
            "suggestions": self.suggestions.values,
            "semantic": self.semantic.status() if hasattr(self, "semantic") else None,
            "min_human_episodes": self.settings.min_human_episodes,
        }


def shlex_quote(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"
