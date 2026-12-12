#!/usr/bin/env python3
"""Linux guest input recorder (M0).

Reads every X11 input event of the guest display via XInput2 raw events and
writes one JSON object per line to stdout (schema ``guest-event/v1``).
Pure ctypes against libX11/libXi: nothing to install in the pinned Cua image.

Provenance is decided on the input path itself, not guessed from a device flag:
the executor appends dispatch markers to ``--dispatch-log`` immediately before and
after it injects an action. Those markers enter this same ordered stream on the
guest clock. Events inside an open dispatch window that match its operation are
``origin=agent`` with the dispatch token; every other input is ``origin=human``
(``input_source=viewer``: the guest has no other interactive input path).
Unclear matches stay ``unknown``. All synthetic input in the Cua image arrives
through the same XTEST device, so the device id alone cannot separate them.
"""

import argparse
import ctypes as C
import ctypes.util
import json
import os
import select
import sys
import time
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from provenance import Provenance  # noqa: E402

SCHEMA = "guest-event/v1"

# --- Xlib / XInput2 bindings -------------------------------------------------
x11 = C.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
xi = C.CDLL(ctypes.util.find_library("Xi") or "libXi.so.6")

Window = C.c_ulong
Atom = C.c_ulong
Time = C.c_ulong
GenericEvent = 35
PropertyNotify = 28
PropertyChangeMask = 1 << 22
XI_RawKeyPress, XI_RawKeyRelease = 13, 14
XI_RawButtonPress, XI_RawButtonRelease, XI_RawMotion = 15, 16, 17
XIAllDevices, XIAllMasterDevices = 0, 1
XI_LASTEVENT = 26


class XEvent(C.Union):
    _fields_ = [("type", C.c_int), ("pad", C.c_long * 24)]


class XGenericEventCookie(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int),
                ("display", C.c_void_p), ("extension", C.c_int), ("evtype", C.c_int),
                ("cookie", C.c_uint), ("data", C.c_void_p)]


class XPropertyEvent(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int),
                ("display", C.c_void_p), ("window", Window), ("atom", Atom),
                ("time", Time), ("state", C.c_int)]


class XIValuatorState(C.Structure):
    _fields_ = [("mask_len", C.c_int), ("mask", C.POINTER(C.c_ubyte)),
                ("values", C.POINTER(C.c_double))]


class XIRawEvent(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int),
                ("display", C.c_void_p), ("extension", C.c_int), ("evtype", C.c_int),
                ("time", Time), ("deviceid", C.c_int), ("sourceid", C.c_int),
                ("detail", C.c_int), ("flags", C.c_int),
                ("valuators", XIValuatorState), ("raw_values", C.POINTER(C.c_double))]


class XIEventMask(C.Structure):
    _fields_ = [("deviceid", C.c_int), ("mask_len", C.c_int), ("mask", C.POINTER(C.c_ubyte))]


class XIDeviceInfo(C.Structure):
    _fields_ = [("deviceid", C.c_int), ("name", C.c_char_p), ("use", C.c_int),
                ("attachment", C.c_int), ("enabled", C.c_int), ("num_classes", C.c_int),
                ("classes", C.c_void_p)]


x11.XOpenDisplay.restype = C.c_void_p
x11.XOpenDisplay.argtypes = [C.c_char_p]
x11.XDefaultRootWindow.restype = Window
x11.XDefaultRootWindow.argtypes = [C.c_void_p]
x11.XConnectionNumber.argtypes = [C.c_void_p]
x11.XPending.argtypes = [C.c_void_p]
x11.XNextEvent.argtypes = [C.c_void_p, C.POINTER(XEvent)]
x11.XGetEventData.argtypes = [C.c_void_p, C.POINTER(XGenericEventCookie)]
x11.XFreeEventData.argtypes = [C.c_void_p, C.POINTER(XGenericEventCookie)]
x11.XQueryExtension.argtypes = [C.c_void_p, C.c_char_p, C.POINTER(C.c_int),
                                C.POINTER(C.c_int), C.POINTER(C.c_int)]
x11.XInternAtom.restype = Atom
x11.XInternAtom.argtypes = [C.c_void_p, C.c_char_p, C.c_int]
x11.XSelectInput.argtypes = [C.c_void_p, Window, C.c_long]
x11.XFlush.argtypes = [C.c_void_p]
x11.XFree.argtypes = [C.c_void_p]
x11.XGetWindowProperty.argtypes = [C.c_void_p, Window, Atom, C.c_long, C.c_long, C.c_int,
                                   Atom, C.POINTER(Atom), C.POINTER(C.c_int),
                                   C.POINTER(C.c_ulong), C.POINTER(C.c_ulong),
                                   C.POINTER(C.POINTER(C.c_ubyte))]
x11.XQueryPointer.argtypes = [C.c_void_p, Window, C.POINTER(Window), C.POINTER(Window),
                              C.POINTER(C.c_int), C.POINTER(C.c_int), C.POINTER(C.c_int),
                              C.POINTER(C.c_int), C.POINTER(C.c_uint)]
x11.XkbKeycodeToKeysym.restype = C.c_ulong
x11.XkbKeycodeToKeysym.argtypes = [C.c_void_p, C.c_ubyte, C.c_int, C.c_int]
x11.XKeysymToString.restype = C.c_char_p
x11.XKeysymToString.argtypes = [C.c_ulong]
xi.XIQueryVersion.argtypes = [C.c_void_p, C.POINTER(C.c_int), C.POINTER(C.c_int)]
xi.XISelectEvents.argtypes = [C.c_void_p, Window, C.POINTER(XIEventMask), C.c_int]
xi.XIQueryDevice.restype = C.POINTER(XIDeviceInfo)
xi.XIQueryDevice.argtypes = [C.c_void_p, C.c_int, C.POINTER(C.c_int)]
xi.XIFreeDeviceInfo.argtypes = [C.POINTER(XIDeviceInfo)]

# --- Recorder -----------------------------------------------------------------
class Recorder:
    def __init__(self, display_name, dispatch_log, motion_interval, native=False):
        self.native = native
        self.dpy = x11.XOpenDisplay(display_name.encode() if display_name else None)
        if not self.dpy:
            raise SystemExit(f"cannot open display {display_name!r}")
        self.root = x11.XDefaultRootWindow(self.dpy)
        self.recorder_id = uuid.uuid4().hex
        self.seq = 0
        self.t0 = time.monotonic()
        self.prov = Provenance()
        self.motion_interval = motion_interval
        self.pending_motion = None
        self.last_motion_emit = 0.0
        self.last_pos = None
        self.active_window = None
        self.last_focus_poll = 0.0
        self.devices = {}
        self.dispatch_path = dispatch_log
        self.save_marker = dispatch_log + ".submit" if dispatch_log else None
        self.dispatch_fh = None
        self.dispatch_buf = ""
        self.a_active = x11.XInternAtom(self.dpy, b"_NET_ACTIVE_WINDOW", 0)
        self.a_name = x11.XInternAtom(self.dpy, b"_NET_WM_NAME", 0)
        self.a_utf8 = x11.XInternAtom(self.dpy, b"UTF8_STRING", 0)
        self.a_class = x11.XInternAtom(self.dpy, b"WM_CLASS", 0)
        self._init_xi()

    def _init_xi(self):
        op, ev, err = C.c_int(), C.c_int(), C.c_int()
        if not x11.XQueryExtension(self.dpy, b"XInputExtension", C.byref(op), C.byref(ev), C.byref(err)):
            raise SystemExit("XInputExtension missing")
        self.xi_opcode = op.value
        major, minor = C.c_int(2), C.c_int(2)
        if xi.XIQueryVersion(self.dpy, C.byref(major), C.byref(minor)) != 0:
            raise SystemExit("XInput 2.2 not available")
        n = C.c_int()
        info = xi.XIQueryDevice(self.dpy, XIAllDevices, C.byref(n))
        for i in range(n.value):
            self.devices[info[i].deviceid] = info[i].name.decode(errors="replace")
        xi.XIFreeDeviceInfo(info)
        mask_len = (XI_LASTEVENT >> 3) + 1
        buf = (C.c_ubyte * mask_len)()
        for e in (XI_RawKeyPress, XI_RawKeyRelease, XI_RawButtonPress, XI_RawButtonRelease, XI_RawMotion):
            buf[e >> 3] |= 1 << (e & 7)
        m = XIEventMask(XIAllMasterDevices, mask_len, C.cast(buf, C.POINTER(C.c_ubyte)))
        xi.XISelectEvents(self.dpy, self.root, C.byref(m), 1)
        x11.XSelectInput(self.dpy, self.root, PropertyChangeMask)
        x11.XFlush(self.dpy)

    # -- helpers
    def _prop(self, win, atom, req_type, fmt_bytes):
        at, af = Atom(), C.c_int()
        nitems, after = C.c_ulong(), C.c_ulong()
        data = C.POINTER(C.c_ubyte)()
        ok = x11.XGetWindowProperty(self.dpy, win, atom, 0, 4096, 0, req_type, C.byref(at),
                                    C.byref(af), C.byref(nitems), C.byref(after), C.byref(data))
        if ok != 0 or not data:
            return None
        try:
            if fmt_bytes == "window":
                return C.cast(data, C.POINTER(Window))[0] if nitems.value else None
            return bytes(data[: nitems.value])
        finally:
            x11.XFree(data)

    def window_info(self):
        win = self._prop(self.root, self.a_active, 33, "window")  # XA_WINDOW
        if not win:
            return None
        name = self._prop(win, self.a_name, self.a_utf8, "bytes") or b""
        cls = (self._prop(win, self.a_class, 31, "bytes") or b"").split(b"\0")  # XA_STRING
        return {"window_id": hex(win), "title": name.decode(errors="replace"),
                "app": cls[1].decode(errors="replace") if len(cls) > 1 else None}

    def pointer(self):
        r, ch = Window(), Window()
        rx, ry, wx, wy, mask = C.c_int(), C.c_int(), C.c_int(), C.c_int(), C.c_uint()
        x11.XQueryPointer(self.dpy, self.root, C.byref(r), C.byref(ch), C.byref(rx), C.byref(ry),
                          C.byref(wx), C.byref(wy), C.byref(mask))
        return rx.value, ry.value, mask.value

    def emit(self, ev, now, classify=True):
        self.seq += 1
        base = {"schema": SCHEMA, "recorder_id": self.recorder_id, "seq": self.seq,
                "captured_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "monotonic_ms": round((now - self.t0) * 1000, 1),
                "coordinate_space": "guest_desktop_pixels"}
        if classify:
            origin, source, token = self.prov.classify(ev, now)
            if self.native and "device" in ev:
                # native X11: physical devices are the person; XTEST is synthetic input
                xtest = "XTEST" in (ev.get("device") or "")
                if origin == "agent" and not xtest:
                    origin, source, token = "human", "physical", None
                elif origin == "human":
                    origin, source = ("unknown", "guest_other") if xtest else ("human", "physical")
            base.update(origin=origin, input_source=source)
            if token:
                base["dispatch_token"] = token
            if self.save_marker and ev["type"] in ("button_press", "key_press"):
                self.mark_submit(ev, token if origin == "agent" else None)
        base.update(ev)
        sys.stdout.write(json.dumps(base, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    def mark_submit(self, ev, token):
        """Publish a single-use proof of an agent press, never human input or typed text."""
        try:
            if not token or not (ev.get("button") == 1 or ev.get("key") in ("Return", "KP_Enter", "space")):
                if os.path.exists(self.save_marker):
                    os.unlink(self.save_marker)
                return
            trigger = f'{ev["x"]},{ev["y"]}' if ev["type"] == "button_press" else "keyboard"
            with open(self.save_marker + ".tmp", "w", encoding="utf-8") as marker:
                json.dump({"at": time.time_ns() // 1_000_000, "trigger": trigger, "token": token}, marker)
            os.replace(self.save_marker + ".tmp", self.save_marker)
        except OSError:
            # A disabled undo integration must not interrupt event recording.
            pass

    # -- sources
    def read_dispatch(self, now):
        if not self.dispatch_path:
            return
        if self.dispatch_fh is None:
            try:
                self.dispatch_fh = open(self.dispatch_path, "r", encoding="utf-8")
                self.dispatch_fh.seek(0, os.SEEK_END)  # only markers after start
            except FileNotFoundError:
                return
        chunk = self.dispatch_fh.read()
        if not chunk:
            return
        self.dispatch_buf += chunk
        *lines, self.dispatch_buf = self.dispatch_buf.split("\n")
        for line in lines:
            if not line.strip():
                continue
            try:
                m = json.loads(line)
                m["token"], m["phase"]
            except (ValueError, KeyError, TypeError):
                self.emit({"type": "gap", "reason": "invalid_dispatch_marker"}, now, classify=False)
                continue
            self.flush_motion(now, force=True)
            self.prov.marker(m, now)
            self.emit({"type": "dispatch_" + m["phase"], "dispatch_token": m["token"],
                       "op": m.get("op"), "x": m.get("x"), "y": m.get("y"),
                       "text_len": len(m.get("text") or "")}, now, classify=False)

    def flush_motion(self, now, force=False):
        if self.pending_motion and (force or now - self.last_motion_emit >= self.motion_interval):
            ev = self.pending_motion
            self.pending_motion = None
            self.last_motion_emit = now
            self.emit(ev, ev.pop("_t"))

    def check_focus(self, now):
        info = self.window_info()
        key = info and (info["window_id"], info["title"])
        if key != self.active_window:
            self.active_window = key
            self.emit({"type": "window_focus", **(info or {"window_id": None})}, now, classify=False)

    def handle_raw(self, raw, evtype, now):
        x, y, mods = self.pointer()
        dev = {"device_id": raw.sourceid, "device": self.devices.get(raw.sourceid, "?")}
        if evtype == XI_RawMotion:
            if (x, y) != self.last_pos:
                self.last_pos = (x, y)
                self.pending_motion = {"type": "pointer_move", "x": x, "y": y, "_t": now, **dev}
            return
        self.flush_motion(now, force=True)
        if evtype in (XI_RawButtonPress, XI_RawButtonRelease):
            b = raw.detail
            if b in (4, 5, 6, 7):
                if evtype == XI_RawButtonPress:
                    d = {4: "up", 5: "down", 6: "left", 7: "right"}[b]
                    self.emit({"type": "scroll", "direction": d, "x": x, "y": y, **dev}, now)
                return
            t = "button_press" if evtype == XI_RawButtonPress else "button_release"
            self.emit({"type": t, "button": b, "x": x, "y": y, **dev}, now)
        else:
            ks = x11.XkbKeycodeToKeysym(self.dpy, raw.detail, 0, 0)
            name = x11.XKeysymToString(ks)
            t = "key_press" if evtype == XI_RawKeyPress else "key_release"
            self.emit({"type": t, "keycode": raw.detail,
                       "key": name.decode() if name else None, "modifiers": mods & 0xFF, **dev}, now)

    def run(self, duration=None):
        now = time.monotonic()
        self.emit({"type": "recorder_start", "devices": self.devices,
                   "display": os.environ.get("DISPLAY")}, now, classify=False)
        self.check_focus(now)
        fd = x11.XConnectionNumber(self.dpy)
        ev = XEvent()
        while duration is None or time.monotonic() - self.t0 < duration:
            select.select([fd], [], [], 0.05)
            now = time.monotonic()
            self.read_dispatch(now)
            focus_dirty = False
            while x11.XPending(self.dpy):
                x11.XNextEvent(self.dpy, C.byref(ev))
                now = time.monotonic()
                if ev.type == PropertyNotify:
                    pe = C.cast(C.byref(ev), C.POINTER(XPropertyEvent)).contents
                    if pe.atom in (self.a_active, self.a_name):
                        focus_dirty = True
                    continue
                if ev.type != GenericEvent:
                    continue
                cookie = C.cast(C.byref(ev), C.POINTER(XGenericEventCookie)).contents
                if cookie.extension != self.xi_opcode or not x11.XGetEventData(self.dpy, C.byref(cookie)):
                    continue
                try:
                    raw = C.cast(cookie.data, C.POINTER(XIRawEvent)).contents
                    # markers written just before this input must be applied first
                    self.read_dispatch(now)
                    self.handle_raw(raw, cookie.evtype, now)
                finally:
                    x11.XFreeEventData(self.dpy, C.byref(cookie))
            if focus_dirty or now - self.last_focus_poll >= 0.5:
                self.last_focus_poll = now
                self.check_focus(now)
            self.flush_motion(now)
        self.flush_motion(time.monotonic(), force=True)
        self.emit({"type": "recorder_stop"}, time.monotonic(), classify=False)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--display", default=os.environ.get("DISPLAY", ":1"))
    p.add_argument("--dispatch-log", default="/run/copilot/dispatch.jsonl")
    p.add_argument("--motion-interval", type=float, default=0.1)
    p.add_argument("--duration", type=float, help="stop after N seconds (tests)")
    p.add_argument("--native", action="store_true", help="native X11 session: physical devices = human")
    a = p.parse_args()
    try:
        Recorder(a.display, a.dispatch_log, a.motion_interval, native=a.native).run(a.duration)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
