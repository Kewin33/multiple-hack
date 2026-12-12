"""Capture: raw guest events -> stored events -> normalized actions + deduplicated frames.

Raw events, normalized actions (the action chain), detected patterns and plans
are separate data. Agent actions are recorded but never count as human repetitions.
"""

from __future__ import annotations

import hashlib
import queue
import threading
import time

from copilot.desktop import a11y
from copilot.storage.db import Store, dumps, new_id, now_iso

SHIFTED = {"1": "!", "2": "@", "3": "#", "4": "$", "5": "%", "6": "^", "7": "&", "8": "*", "9": "(", "0": ")",
           "minus": "_", "equal": "+", "comma": "<", "period": ">", "slash": "?", "semicolon": ":",
           "apostrophe": '"'}
PLAIN = {"space": " ", "minus": "-", "equal": "=", "comma": ",", "period": ".", "slash": "/", "semicolon": ";",
         "apostrophe": "'", "udiaeresis": "ü", "adiaeresis": "ä", "odiaeresis": "ö", "ssharp": "ß",
         "Udiaeresis": "Ü", "Adiaeresis": "Ä", "Odiaeresis": "Ö", "at": "@", "ampersand": "&", "EuroSign": "€", "idotless": "ı"}
MODIFIER_KEYS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L", "Super_R",
                 "ISO_Level3_Shift", "Caps_Lock"}
TEXT_IDLE_S = 1.5
FRAME_SETTLE_S = 0.7


def key_char(key: str | None, mods: int) -> str | None:
    if not key:
        return None
    shift = bool(mods & 1)
    if len(key) == 1:
        if key.isalpha():
            return key.upper() if shift else key
        return SHIFTED.get(key, key) if shift else key
    if shift and key in SHIFTED:
        return SHIFTED[key]
    if len(key) == 5 and key[0] == "U":
        try:
            return chr(int(key[1:], 16))
        except ValueError:
            return None
    return PLAIN.get(key)


class Capture:
    def __init__(self, store: Store, desktop, settings, telemetry=None):
        self.store = store
        self.desktop = desktop
        self.settings = settings
        self.q: queue.Queue = queue.Queue()
        self.session_id: str | None = None
        self.paused = False
        self.last_human_input = 0.0
        self.last_unknown_input = 0.0
        self.current_title = ""
        self.window_by_id: dict = {}
        self.text: dict | None = None  # open typing segment
        self.held_mods: dict[str, set] = {}  # origin -> held modifier keys (from the key events themselves)
        self.pending_frame_at: float | None = None
        self.unenriched: list[str] = []
        self.last_hash: str | None = None
        self.frames_sent = 0
        self.frames_deduped = 0
        self.gaps = 0
        self.seq = 0
        self.lock = threading.Lock()
        self.stop_flag = threading.Event()
        self.frame_due = threading.Event()
        (settings.data_dir / "pending").mkdir(parents=True, exist_ok=True)
        (settings.data_dir / "artifacts").mkdir(parents=True, exist_ok=True)

    # -- recorder callback (reader thread)
    def on_event(self, ev: dict):
        self.q.put(ev)

    def start(self, session_id: str):
        self.session_id = session_id
        threading.Thread(target=self._loop, daemon=True, name="capture").start()
        threading.Thread(target=self._frames_loop, daemon=True, name="frames").start()

    def stop(self):
        self.stop_flag.set()

    # -- main loop
    def _loop(self):
        while not self.stop_flag.is_set():
            try:
                ev = self.q.get(timeout=0.3)
            except queue.Empty:
                self._maybe_flush_text(time.monotonic())
                continue
            try:
                self._handle(ev)
            except Exception as e:  # never lose the loop; record a gap instead
                self._gap(f"capture_error: {e}")

    def _gap(self, reason: str):
        self.gaps += 1
        with self.store.tx():
            self.store.x("INSERT INTO events(id,session_id,recorder_id,seq,captured_at,received_at,origin,type,payload)"
                         " VALUES(?,?,?,?,?,?,?,?,?)",
                         (new_id("ev"), self.session_id, "host", -self.gaps, now_iso(), now_iso(), "unknown", "gap",
                          dumps({"reason": reason})))
            self.store.ui_event("capture.gap", payload={"reason": reason}, session_id=self.session_id)

    def _handle(self, ev: dict):
        t = ev["type"]
        now = time.monotonic()
        if self.paused and t not in ("recorder_start", "recorder_stop"):
            return
        origin = ev.get("origin", "unknown" if t not in ("window_focus", "dispatch_begin", "dispatch_end",
                                                         "recorder_start", "recorder_stop", "gap") else None)
        if t == "window_focus":
            self.current_title = ev.get("title") or ""
        if origin == "human" and t != "pointer_move":
            self.last_human_input = now
        elif origin == "unknown" and t != "pointer_move":
            self.last_unknown_input = now
        if t == "pointer_move":
            return  # bundled away; position is part of clicks
        eid = new_id("ev")
        payload = {k: v for k, v in ev.items() if k not in (
            "schema", "recorder_id", "seq", "captured_at", "monotonic_ms", "origin", "input_source",
            "dispatch_token", "type", "desktop_epoch", "received_at_monotonic")}
        with self.store.tx():
            self.store.x(
                "INSERT OR IGNORE INTO events(id,session_id,recorder_id,seq,captured_at,monotonic_ms,received_at,origin,"
                "input_source,dispatch_token,type,window_title,payload,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (eid, self.session_id, ev.get("recorder_id"), ev.get("seq"), ev.get("captured_at"),
                 ev.get("monotonic_ms"), now_iso(), origin, ev.get("input_source"), ev.get("dispatch_token"), t,
                 self.current_title, dumps(payload), time.time() + self.settings.buffer_retention_s))
        if t == "gap":
            self.gaps += 1
        self._normalize(ev, eid, origin, now)

    # -- normalization into actions
    def _new_action(self, kind, origin, now, **kw) -> str:
        self.seq += 1
        aid = new_id("ac")
        with self.store.tx():
            self.store.x("INSERT INTO actions(id,session_id,seq,t,origin,kind,window_title,target,text,x,y,event_ids,"
                         "dispatch_token) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (aid, self.session_id, self.seq, time.time(), origin, kind, kw.get("title", self.current_title),
                          dumps(kw.get("target")) if kw.get("target") else None, kw.get("text"), kw.get("x"),
                          kw.get("y"), dumps(kw.get("event_ids", [])), kw.get("token")))
            self.store.ui_event("action.recorded", aid, {"kind": kind, "origin": origin, "title": self.current_title,
                                                         "text": kw.get("text"), "x": kw.get("x"), "y": kw.get("y")},
                                session_id=self.session_id)
        with self.lock:
            self.unenriched.append(aid)
            self.pending_frame_at = now + FRAME_SETTLE_S
        return aid

    def _flush_text(self, now):
        seg, self.text = self.text, None
        if seg and seg["text"]:
            self._new_action("type_text", seg["origin"], now, text=seg["text"], title=seg["title"],
                             event_ids=seg["events"], token=seg.get("token"))

    def _maybe_flush_text(self, now):
        if self.text and now - self.text["last"] > TEXT_IDLE_S:
            self._flush_text(now)
        with self.lock:
            due = self.pending_frame_at is not None and now >= self.pending_frame_at
        if due:
            self.frame_due.set()

    def _normalize(self, ev, eid, origin, now):
        t = ev["type"]
        if t == "key_release":
            if ev.get("key") in MODIFIER_KEYS:
                self.held_mods.setdefault(origin, set()).discard(ev.get("key"))
            return
        if t in ("key_press",):
            held = self.held_mods.setdefault(origin, set())
            if ev.get("key") in MODIFIER_KEYS:
                held.add(ev.get("key"))
                return
            mods = (1 if held & {"Shift_L", "Shift_R"} else 0) | (4 if held & {"Control_L", "Control_R"} else 0)
            ch = key_char(ev.get("key"), mods)
            ctrl = bool(mods & 4)
            if ch is not None and not ctrl:
                if self.text and (self.text["origin"] != origin):
                    self._flush_text(now)
                if not self.text:
                    self.text = {"text": "", "origin": origin, "title": self.current_title, "events": [], "last": now,
                                 "token": ev.get("dispatch_token")}
                self.text["text"] += ch
                self.text["events"].append(eid)
                self.text["last"] = now
                return
            if ev.get("key") == "BackSpace" and self.text and self.text["origin"] == origin:
                self.text["text"] = self.text["text"][:-1]
                self.text["last"] = now
                return
            self._flush_text(now)
            name = ("ctrl+" if ctrl else "") + (ev.get("key") or "?")
            self._new_action("key", origin, now, text=name, event_ids=[eid], token=ev.get("dispatch_token"))
        elif t == "button_press" and ev.get("button") in (1, 2, 3):
            self._flush_text(now)
            self._new_action("click", origin, now, x=ev.get("x"), y=ev.get("y"), event_ids=[eid],
                             token=ev.get("dispatch_token"))
        elif t == "scroll":
            self._flush_text(now)
            last = self.store.one("SELECT id,kind,origin,t FROM actions WHERE session_id=? ORDER BY seq DESC LIMIT 1",
                                  (self.session_id,))
            if last and last["kind"] == "scroll" and last["origin"] == origin and time.time() - last["t"] < 2:
                return
            self._new_action("scroll", origin, now, text=ev.get("direction"), x=ev.get("x"), y=ev.get("y"),
                             event_ids=[eid])
        elif t == "window_focus":
            self._flush_text(now)
            if ev.get("title"):
                self._new_action("focus", None, now, title=ev.get("title"), event_ids=[eid])
        elif t in ("dispatch_begin", "dispatch_end", "recorder_start", "recorder_stop", "gap"):
            if t == "gap":
                self.store.ui_event("capture.gap", payload={"reason": ev.get("reason")}, session_id=self.session_id)

    # -- frames + a11y enrichment (separate thread: guest calls are slow)
    def _frames_loop(self):
        while not self.stop_flag.is_set():
            self.frame_due.wait(timeout=0.5)
            now = time.monotonic()
            with self.lock:
                due = self.pending_frame_at is not None and now >= self.pending_frame_at
                if not due:
                    self.frame_due.clear()
                    continue
                self.pending_frame_at = None
                ids, self.unenriched = self.unenriched, []
                self.frame_due.clear()
            try:
                frame_id = self.capture_frame()
                tree = self.desktop.a11y_tree()
                self._enrich(ids, frame_id, tree)
            except Exception as e:
                self._gap(f"frame_error: {e}")
                self._enrich(ids, None, {})

    def capture_frame(self, reason: str = "settled") -> str | None:
        png = self.desktop.screenshot()
        h = hashlib.sha256(png).hexdigest()
        existing = self.store.one("SELECT id, availability FROM artifacts WHERE sha256=?", (h,))
        changed = h != self.last_hash
        self.last_hash = h
        if existing and existing["availability"] == "present":
            aid = existing["id"]
        else:
            aid = new_id("fr")
            path = self.settings.data_dir / "pending" / f"{h}.png"
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(png)
            tmp.replace(path)  # complete file first, then reference it
            with self.store.tx():
                self.store.x("INSERT OR REPLACE INTO artifacts(id,sha256,kind,width,height,bytes,path,retention,expires_at,"
                             "availability,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                             (aid, h, "screenshot", 1200, 750, len(png), str(path.relative_to(self.settings.data_dir)),
                              "pending", time.time() + self.settings.buffer_retention_s, "present", now_iso()))
        with self.store.tx():
            self.store.x("INSERT INTO events(id,session_id,recorder_id,seq,captured_at,received_at,origin,type,"
                         "window_title,payload,artifact_id,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                         (new_id("ev"), self.session_id, "host-frames", int(time.time() * 1000), now_iso(), now_iso(),
                          None, "frame", self.current_title, dumps({"changed": changed, "reason": reason}), aid,
                          time.time() + self.settings.buffer_retention_s))
        if changed:
            self.frames_sent += 1
        else:
            self.frames_deduped += 1
        self.store.volatile("frame.captured", {"frame_id": aid, "changed": changed, "sent": self.frames_sent,
                                               "deduped": self.frames_deduped})
        return aid

    def _enrich(self, action_ids, frame_id, tree):
        win = a11y.window_name(tree)
        for aid in action_ids:
            a = self.store.one("SELECT * FROM actions WHERE id=?", (aid,))
            if not a:
                continue
            target = None
            if a["kind"] == "click" and a["x"] is not None:
                target = a11y.hit_test(tree, a["x"], a["y"])
            elif a["kind"] == "type_text":
                target = a11y.find_by_value(tree, a["text"] or "")
            with self.store.tx():
                self.store.x("UPDATE actions SET frame_id=?, target=COALESCE(?, target), window_title=COALESCE(NULLIF(?,''),"
                             " window_title) WHERE id=?", (frame_id, dumps(target) if target else None,
                                                           win if a["kind"] != "focus" else "", aid))
                self.store.ui_event("action.enriched", aid, {"target": target, "frame_id": frame_id},
                                    session_id=self.session_id)

    # -- status
    def status(self):
        return {"paused": self.paused, "frames_sent": self.frames_sent, "frames_deduped": self.frames_deduped,
                "gaps": self.gaps, "last_human_input_s_ago": round(time.monotonic() - self.last_human_input, 1)
                if self.last_human_input else None}
