"""XEmbed tray for XFCE panels that miss Electron's StatusNotifierItem."""
import sys
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

icon = Gtk.StatusIcon.new_from_file(sys.argv[1])
icon.set_title("Marble")
icon.set_name("marble")
icon.set_tooltip_text("Marble")
icon.connect("activate", lambda *_: print("console", flush=True))
menu = Gtk.Menu()
items = {}
for command, label in [
    ("console", "Open Marble Console"),
    ("prefs", "Preferences"),
    ("restart", "Restart"),
    ("pause", "Pause"),
    ("quit", "Quit"),
]:
    item = Gtk.MenuItem.new_with_label(label)
    item.connect("activate", lambda _, key=command: print(key, flush=True))
    items[command] = item
    menu.append(item)
menu.show_all()


def popup(status, button, timestamp):
    menu.popup(None, None, Gtk.StatusIcon.position_menu, status, button, timestamp)


def receive(stream, condition):
    line = stream.readline()
    if not line:
        Gtk.main_quit()
        return False
    paused = line.strip() == "paused"
    items["pause"].set_label("Resume" if paused else "Pause")
    icon.set_tooltip_text("Marble · Paused" if paused else "Marble")
    return True


def check_panel():
    if not icon.is_embedded():
        Gtk.main_quit()
    return False


icon.connect("popup-menu", popup)
GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP, receive)
GLib.timeout_add(3000, check_panel)
Gtk.main()
