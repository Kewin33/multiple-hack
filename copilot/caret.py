"""Native X11 helper. Use system PyGObject and the application's pure Python Xlib."""

import json
import subprocess
import re
import sys
import time
import gi

gi.require_version("Atspi", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Atspi as A, Gtk, GLib, Gdk, Pango

sys.path.append(sys.argv[1])
from Xlib import X, XK, display


def emit(**data):
    print(json.dumps(data), flush=True)


class Caret:
    def __init__(self):
        self.prefs = {"enabled": False, "keys": {}}
        self.browser_only = "--browser-only" in sys.argv
        self.serial = 0
        self.field = self.undo = self.preview = None
        self.due = self.first = 0
        self.x = display.Display()
        self.root = self.x.screen().root
        self.bound = {}
        self.active_atom = self.x.intern_atom("_NET_ACTIVE_WINDOW")
        self.window_id = None
        self.request = None
        self.window = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.window.set_accept_focus(False)
        self.window.set_focus_on_map(False)
        self.window.set_keep_above(True)
        self.window.set_type_hint(Gdk.WindowTypeHint.TOOLTIP)
        self.label = Gtk.Label()
        self.window.add(self.label)
        self.listener = A.EventListener.new(self.event)
        for event in (
            "object:text-changed",
            "object:state-changed:focused",
            "object:text-caret-moved",
            "window:deactivate",
        ):
            self.listener.register(event)
        GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP, self.receive)
        GLib.timeout_add(40, self.tick)
        emit(status="Desktop ready")

    def receive(self, stream, condition):
        line = stream.readline()
        if not line:
            Gtk.main_quit()
            return False
        msg = json.loads(line)
        if "enabled" in msg:
            previous = self.prefs
            self.prefs = msg
            self.hide()
            if not msg["enabled"]:
                self.field = self.undo = None
                self.bind()
            elif previous.get("trigger", msg["trigger"]) != msg["trigger"]:
                self.due = time.monotonic() + (
                    0.65 if self.demo_field(self.field) else 0
                )
        elif (
            msg.get("id") == self.serial and msg.get("suffix") and self.prefs["enabled"]
        ):
            try:
                if self.context() == self.request:
                    self.show(msg["suffix"])
            except GLib.Error:
                self.hide()
        return True

    def eligible(self, obj):
        if not self.prefs["enabled"] or not obj:
            return False
        states = obj.get_state_set()
        if not all(
            states.contains(s)
            for s in (A.StateType.FOCUSED, A.StateType.EDITABLE, A.StateType.SHOWING)
        ):
            return False
        if obj.get_role() not in (
            A.Role.ENTRY,
            A.Role.TEXT,
            A.Role.PARAGRAPH,
            A.Role.DOCUMENT_TEXT,
        ):
            return False
        if self.browser_only:
            app = obj.get_application()
            if not app or not re.search(
                r"chrome|chromium|firefox|brave|microsoft edge|vivaldi",
                app.get_name() or "",
                re.I,
            ):
                return False
            # Web documents only. Skip browser chrome, address bars and dialogs.
            ancestor = obj
            for _ in range(64):
                ancestor = ancestor.get_parent()
                if not ancestor:
                    return False
                if ancestor.get_role() == A.Role.DOCUMENT_WEB:
                    break
            else:
                return False
        if re.search(
            r"password|passwort|passcode|security code|api key|credit card|secret|token",
            obj.get_name() or "",
            re.I,
        ):
            return False
        attrs = obj.get_attributes()
        if (
            attrs.get("text-input-type") == "password"
            or attrs.get("type") == "password"
        ):
            return False
        # Let the demo page offer its precise visible matches before searching history.
        node = obj
        for _ in range(24):
            if not node:
                break
            if node.get_role() == A.Role.FRAME:
                if (node.get_name() or "").startswith("Marble Console"):
                    return False
                break
            node = node.get_parent()
        return True

    def demo_field(self, obj):
        if not obj:
            return False
        for _ in range(24):
            if not obj:
                break
            if obj.get_role() == A.Role.FRAME:
                return (obj.get_name() or "").startswith(
                    ("CRM – Neuer Kontakt", "Support Desk")
                )
            obj = obj.get_parent()
        return False

    def active_id(self):
        prop = self.root.get_full_property(self.active_atom, X.AnyPropertyType)
        return prop.value[0] if prop else None

    def context(self):
        obj = self.field
        if not self.eligible(obj) or self.window_id != self.active_id():
            return None
        if obj.get_description() == "Marble inline completion available":
            return None
        offset = obj.get_caret_offset()
        count = obj.get_character_count()
        if offset < 1 or offset != count or obj.get_n_selections():
            return None
        return offset, A.Text.get_text(obj, max(0, offset - 240), offset)

    def event(self, event, *_):
        if not self.prefs["enabled"]:
            return
        obj = event.source
        try:
            if (
                event.type.startswith("window:")
                or "state-changed:focused" in event.type
            ):
                if (
                    self.field
                    and self.eligible(self.field)
                    and (not event.detail1 or obj == self.field)
                ):
                    return
                self.undo = None
                self.hide()
                self.window_id = self.active_id()
                self.field = obj if event.detail1 and self.eligible(obj) else None
            elif "text-changed" in event.type and self.eligible(obj):
                self.window_id = self.active_id()
                self.field = obj
                self.hide()
                if "insert" in event.type:
                    self.due = (
                        time.monotonic()
                        + self.prefs["idle"]
                        + (0.2 if self.demo_field(obj) else 0)
                    )
            elif self.preview and obj == self.field and self.context() != self.request:
                self.hide()
        except GLib.Error:
            self.hide()

    def bind(self):
        for code, mods in self.bound:
            self.root.ungrab_key(code, mods)
        self.bound.clear()
        keys = self.prefs["keys"]
        active = {}
        if self.preview:
            active = {
                "accept": keys.get("accept", "Tab"),
                "escape": "Escape",
                "stop": keys.get("stop", "Escape"),
            }
        if self.undo:
            active["undo"] = keys.get("undo", "Control+Shift+Z")
        for action, chord in active.items():
            parts = chord.split("+")
            mods = sum(
                {"Control": X.ControlMask, "Shift": X.ShiftMask, "Alt": X.Mod1Mask}[k]
                for k in parts[:-1]
            )
            key = parts[-1]
            code = self.x.keysym_to_keycode(
                XK.string_to_keysym(
                    key.lower() if len(key) == 1 or key == "Space" else key
                )
            )
            if not code:
                continue
            for extra in (0, X.LockMask, X.Mod2Mask, X.Mod2Mask | X.LockMask):
                pair = code, mods | extra
                if pair not in self.bound:
                    self.root.grab_key(*pair, False, X.GrabModeAsync, X.GrabModeAsync)
                    self.bound[pair] = action
        self.x.flush()

    def hide(self):
        self.serial += 1
        self.due = self.first = 0
        self.preview = None
        self.window.hide()
        self.bind()

    def show(self, suffix):
        rect = self.field.get_character_extents(self.request[0] - 1, A.CoordType.SCREEN)
        if rect.height <= 0 or rect.x < 0 or rect.y < 0:
            return
        self.preview = suffix
        self.label.set_markup(
            '<span foreground="#777777">' + GLib.markup_escape_text(suffix) + "</span>"
        )
        self.label.set_max_width_chars(58)
        self.label.set_line_wrap(False)
        self.label.set_ellipsize(Pango.EllipsizeMode.END)
        self.label.show()
        size = self.label.get_preferred_size()[1]
        self.window.resize(size.width, size.height)
        self.window.move(rect.x + rect.width, rect.y)
        self.window.show_all()
        self.bind()
        self.expires = time.monotonic() + 15

    def key(self, action):
        now = time.monotonic()
        if action == "undo" and self.undo:
            field, start, end, suffix, _ = self.undo
            self.undo = None
            self.hide()
            if (
                field == self.field
                and self.eligible(field)
                and field.get_caret_offset() == end
                and A.Text.get_text(field, start, end) == suffix
            ):
                if not field.delete_text(start, end):
                    GLib.timeout_add(120, self.erase, field, start, end, suffix)
            return
        if action != "accept" or not self.preview or self.context() != self.request:
            self.hide()
            return
        if self.prefs["keys"].get("accept", "Tab") == "Tab" and not self.first:
            self.first = now
            return
        if self.first and now - self.first > 0.35:
            self.hide()
            return
        suffix, field, offset = self.preview, self.field, self.request[0]
        self.hide()
        try:
            inserted = field.insert_text(offset, suffix, len(suffix.encode()))
        except GLib.Error:
            inserted = False
        if inserted:
            field.set_caret_offset(offset + len(suffix))
            self.remember(field, offset, suffix)
        else:
            GLib.timeout_add(80, self.type_suffix, field, self.request, suffix)

    def remember(self, field, start, suffix):
        end = start + len(suffix)
        if (
            self.field == field
            and self.eligible(field)
            and A.Text.get_text(field, start, end) == suffix
        ):
            self.undo = field, start, end, suffix, time.monotonic() + 30
            self.due = 0
            self.bind()
        return False

    def type_suffix(self, field, request, suffix):
        if field == self.field and self.context() == request and suffix.isprintable():
            subprocess.run(
                ["xdotool", "type", "--delay", "2", "--file", "-"],
                input=suffix,
                text=True,
                timeout=3,
            )
            GLib.timeout_add(150, self.remember, field, request[0], suffix)
        return False

    def erase(self, field, start, end, suffix):
        if (
            field == self.field
            and self.context()
            and field.get_caret_offset() == end
            and A.Text.get_text(field, start, end) == suffix
        ):
            subprocess.run(
                [
                    "xdotool",
                    "key",
                    "--delay",
                    "4",
                    "--repeat",
                    str(len(suffix)),
                    "BackSpace",
                ],
                timeout=3,
            )
        return False

    def tick(self):
        now = time.monotonic()
        try:
            if (self.preview or self.undo) and self.window_id != self.active_id():
                self.undo = None
                self.hide()
            while self.x.pending_events():
                event = self.x.next_event()
                if event.type == X.KeyPress:
                    self.key(self.bound.get((event.detail, event.state)))
            if self.undo and (
                now > self.undo[-1]
                or self.field != self.undo[0]
                or self.field.get_caret_offset() != self.undo[2]
            ):
                self.undo = None
                self.bind()
            if self.preview and (
                now > self.expires or (self.first and now - self.first > 0.35)
            ):
                self.hide()
            if self.due and now >= self.due:
                self.due = 0
                self.request = self.context()
                if self.request and len(self.request[1].strip()) >= 3:
                    emit(id=self.serial, prefix=self.request[1])
        except (GLib.Error, OSError, subprocess.SubprocessError):
            self.hide()
        return True


if __name__ == "__main__":
    A.init()
    helper = Caret()
    Gtk.main()
