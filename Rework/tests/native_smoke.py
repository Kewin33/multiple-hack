"""Opt-in native smoke test: opens two disposable synthetic windows, then closes them.

Run from the repository root: python -m Rework.tests.native_smoke
No cloud calls or user-document writes.
"""

import time
import tkinter as tk
from unittest.mock import patch

import win32gui
from pynput import mouse

from Rework import desktop, mcp_server


def main():
    desktop.enable_dpi_awareness()
    root = tk.Tk()
    root.title("Rework synthetic smoke A")
    root.geometry("360x120+80+80")
    entry_a = tk.Entry(root)
    entry_a.pack(fill="x", padx=20, pady=40)
    second = tk.Toplevel(root)
    second.title("Rework synthetic smoke B")
    second.geometry("360x120+480+80")
    entry_b = tk.Entry(second)
    entry_b.pack(fill="x", padx=20, pady=40)
    history = desktop.KeyHistory()
    listener = None

    def pump():
        root.after(100, root.quit)
        root.mainloop()

    try:
        pump()
        listener = desktop.start_keyboard(history)
        hwnds = [
            win32gui.GetAncestor(widget.winfo_id(), 2)
            for widget in (root, second)
        ]
        for hwnd, widget, entry, text in zip(
            hwnds, (root, second), (entry_a, entry_b), ("Haus", "Baum")
        ):
            # Grant this disposable test app foreground through a real click.
            # Windows may deny focus stealing to a background shell process.
            widget.attributes("-topmost", True)
            pump()
            point = (entry.winfo_rootx() + 10, entry.winfo_rooty() + 10)
            assert win32gui.GetAncestor(win32gui.WindowFromPoint(point), 2) == hwnd
            pointer = mouse.Controller()
            pointer.position = point
            pointer.click(mouse.Button.left)
            pump()
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            x = (entry.winfo_rootx() + 10 - left) / (right - left - 1)
            y = (entry.winfo_rooty() + 10 - top) / (bottom - top - 1)
            with history.agent_actions():
                mcp_server.click(hwnd, x, y)
                pump()
                mcp_server.type_text(hwnd, text)
                pump()
            assert entry.get() == text, "Native click/type did not reach synthetic entry"
        with history.agent_actions():
            mcp_server.press_keys(hwnds[1], ["ctrl", "a"])
            pump()
            mcp_server.type_text(hwnds[1], "Monda")
            pump()
        assert entry_a.get() == "Haus"
        assert entry_b.get() == "Monda"
        windows = [window for window in desktop.list_windows() if window["window_id"] in hwnds]
        assert len(windows) == 2, "Native window enumeration missed a test window"
        start = time.monotonic()
        with patch.object(desktop, "list_windows", return_value=windows):
            frame = desktop.capture_windows()
        assert len(frame.windows) == 2
        assert all(window["image_box"] for window in frame.windows)
        assert not history.drain()["events"], "Injected keys were counted as human input"
        print(f"PASS: two native windows, click/type/chord, per-HWND composite, "
              f"injected-key exclusion; capture {time.monotonic() - start:.3f}s.")
    finally:
        if listener is not None:
            listener.stop()
            listener.join(timeout=2)
        root.destroy()


if __name__ == "__main__":
    main()
