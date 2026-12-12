"""Provenance of guest input events (pure Python, no X dependency).

The executor opens a dispatch window with a begin marker and closes it with an
end marker. ``cua do`` may return before X has delivered every injected event,
so a closed window stays active while its expected input is still arriving.

Within a window an event is attributed to the agent only if it is exactly what
the dispatched operation predicts: the next expected key of a ``type`` text,
a key of a ``key``/``hotkey`` chord, or a click at the dispatched position up
to the expected count. Anything else is a human intervention (viewer). Several
plausible windows at once yield ``unknown``.
"""

from __future__ import annotations

POSITION_TOLERANCE_PX = 3
QUIET_S = 0.3   # closed window ends after this long without expected input
MAX_TAIL_S = 5.0  # hard cap after the end marker

MODIFIERS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L", "Super_R"}
CHAR_KEYSYM = {
    " ": "space", "-": "minus", "_": "minus", ".": "period", ",": "comma", ":": "semicolon",
    ";": "semicolon", "/": "slash", "?": "slash", "@": "2", "!": "1", "#": "3", "$": "4",
    "%": "5", "&": "7", "*": "8", "(": "9", ")": "0", "+": "equal", "=": "equal",
    "'": "apostrophe", '"': "apostrophe", "\n": "Return", "\t": "Tab", "<": "comma", ">": "period",
}
KEY_ALIASES = {"enter": "Return", "return": "Return", "tab": "Tab", "escape": "Escape", "esc": "Escape",
               "space": "space", "backspace": "BackSpace", "delete": "Delete", "up": "Up", "down": "Down",
               "left": "Left", "right": "Right", "home": "Home", "end": "End", "ctrl": "Control_L",
               "control": "Control_L", "shift": "Shift_L", "alt": "Alt_L", "cmd": "Super_L", "super": "Super_L"}


def char_keysym(ch: str) -> str | None:
    """Level-0 keysym name the recorder reports for a typed character (US layout)."""
    if ch.isalpha() and ch.isascii():
        return ch.lower()
    if ch.isdigit():
        return ch
    return CHAR_KEYSYM.get(ch)


def chord_keysyms(spec: str) -> set[str]:
    out = set()
    for part in spec.replace("+", " ").split():
        out.add(KEY_ALIASES.get(part.lower(), part if len(part) > 1 else part.lower()))
    return out


class Dispatch:
    def __init__(self, m: dict, now: float):
        self.token = m["token"]
        self.op = m.get("op")
        self.x, self.y = m.get("x"), m.get("y")
        self.opened = now
        self.ended: float | None = None
        self.last_match = now
        text = m.get("text") or ""
        self.expected_keys = [k for k in (char_keysym(c) for c in text)] if self.op == "type" else []
        self.key_pos = 0
        self.held: dict[str, int] = {}
        self.chord = chord_keysyms(m.get("text") or "") if self.op in ("key", "hotkey") else set()
        self.clicks_left = {"click": 1, "dclick": 2}.get(self.op, 0)
        self.releases_left = self.clicks_left

    def active(self, now: float) -> bool:
        if self.ended is None:
            return True
        return now - self.last_match <= QUIET_S and now - self.ended <= MAX_TAIL_S

    def done(self) -> bool:
        if self.op == "type":
            return self.key_pos >= len(self.expected_keys) and not any(self.held.values())
        if self.op in ("click", "dclick"):
            return self.clicks_left == 0 and self.releases_left == 0
        return False

    def matches(self, ev: dict) -> bool:
        t = ev["type"]
        if self.op in ("click", "dclick", "move", "drag", "scroll"):
            if self.x is None or ev.get("x") is None:
                return False
            near = abs(ev["x"] - self.x) <= POSITION_TOLERANCE_PX and abs(ev["y"] - self.y) <= POSITION_TOLERANCE_PX
            if t == "pointer_move":
                return near or self.op == "drag"
            if not near:
                return False
            if t == "button_press":
                return self.clicks_left > 0 or self.op == "drag"
            if t == "button_release":
                return self.releases_left > 0 or self.op == "drag"
            return t == "scroll" and self.op == "scroll"
        key = ev.get("key")
        if t not in ("key_press", "key_release") or key is None:
            return False
        if self.op == "type":
            if key in MODIFIERS:
                return True
            if t == "key_press":
                if self.key_pos >= len(self.expected_keys):
                    return False
                want = self.expected_keys[self.key_pos]
                # non-ASCII characters are typed through a temporarily remapped keycode:
                # accept any non-modifier key for that one position
                return want is None or want == key
            return self.held.get(key, 0) > 0
        if self.op in ("key", "hotkey"):
            return key in self.chord or key in MODIFIERS
        return False

    def consume(self, ev: dict, now: float):
        self.last_match = now
        t, key = ev["type"], ev.get("key")
        if t == "button_press":
            self.clicks_left = max(0, self.clicks_left - 1)
        elif t == "button_release":
            self.releases_left = max(0, self.releases_left - 1)
        elif self.op == "type" and key not in MODIFIERS:
            if t == "key_press":
                self.key_pos += 1
                self.held[key] = self.held.get(key, 0) + 1
            elif t == "key_release":
                self.held[key] -= 1


class Provenance:
    def __init__(self):
        self.windows: dict[str, Dispatch] = {}

    def marker(self, m: dict, now: float):
        if m["phase"] == "begin":
            self.windows[m["token"]] = Dispatch(m, now)
        elif m["token"] in self.windows:
            d = self.windows[m["token"]]
            d.ended = now
            d.last_match = now

    def classify(self, ev: dict, now: float) -> tuple[str, str, str | None]:
        """Return (origin, input_source, dispatch_token)."""
        for tok, d in list(self.windows.items()):
            if not d.active(now) or (d.ended is not None and d.done()):
                del self.windows[tok]
        live = [d for d in self.windows.values() if d.matches(ev)]
        if not live:
            return "human", "viewer", None
        if len(live) > 1:
            return "unknown", "unknown", None
        live[0].consume(ev, now)
        return "agent", "executor", live[0].token

    def open_tokens(self) -> list[str]:
        return list(self.windows)
