"""Native Windows observations; no screenshots or key history are written to disk."""

import ctypes
import io
import math
import sys
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass

from PIL import Image, ImageGrab


def enable_dpi_awareness():
    if sys.platform != "win32":
        raise RuntimeError("The Rework desktop runner requires Windows.")
    ctypes.windll.shcore.SetProcessDpiAwareness(2)


def list_windows():
    import win32gui

    windows = []

    def collect(hwnd, _):
        try:
            title = win32gui.GetWindowText(hwnd)
            if not win32gui.IsWindowVisible(hwnd) or not title:
                return
            windows.append({
                "window_id": hwnd,
                "title": title,
                "bounds": list(win32gui.GetWindowRect(hwnd)),
                "minimized": bool(win32gui.IsIconic(hwnd)),
            })
        except win32gui.error:
            # A window can disappear between enumeration and inspection.
            return

    win32gui.EnumWindows(collect, None)
    return sorted(windows, key=lambda window: window["window_id"])


@dataclass
class Frame:
    jpeg: bytes
    windows: list
    timestamp: float


def compose_windows(windows, tile_size=(640, 400)):
    """Concatenate all windows; image_box excludes padding in each tile."""
    columns = max(1, math.ceil(math.sqrt(len(windows))))
    rows = max(1, math.ceil(len(windows) / columns))
    canvas = Image.new("RGB", (columns * tile_size[0], rows * tile_size[1]), "#202020")
    metadata = []
    for index, (window, image) in enumerate(windows):
        item = {**window, "image_box": None}
        if image is not None:
            image = image.convert("RGB")
            image.thumbnail(tile_size)
            x = (index % columns) * tile_size[0]
            y = (index // columns) * tile_size[1]
            canvas.paste(image, (x, y))
            item["image_box"] = [x, y, x + image.width, y + image.height]
        metadata.append(item)
    with io.BytesIO() as buffer:
        canvas.save(buffer, format="JPEG", quality=80)
        return Frame(buffer.getvalue(), metadata, time.time())


def capture_windows():
    windows = []
    for window in list_windows():
        image = None
        if window["minimized"]:
            window["capture_error"] = "minimized"
        else:
            try:
                image = ImageGrab.grab(window=window["window_id"])
                if image.width == 0 or image.height == 0:
                    raise ValueError("empty capture")
            except (OSError, ValueError):
                window["capture_error"] = "unavailable"
        windows.append((window, image))
    return compose_windows(windows)


class KeyHistory:
    def __init__(self, limit=256):
        self._events = deque(maxlen=limit)
        self._lock = threading.Lock()
        self._paused = False
        self._dropped = 0

    def record(self, event):
        with self._lock:
            if self._paused:
                return
            if len(self._events) == self._events.maxlen:
                self._dropped += 1
            self._events.append(event)

    def drain(self):
        with self._lock:
            batch = {"events": list(self._events), "dropped": self._dropped}
            self._events.clear()
            self._dropped = 0
            return batch

    @contextmanager
    def agent_actions(self):
        with self._lock:
            self._paused = True
        try:
            yield
        finally:
            with self._lock:
                self._paused = False


def start_keyboard(history):
    import win32gui
    from pynput import keyboard

    def observe(msg, data):
        # LLKHF_INJECTED: injected input must not count as human repetition.
        if not data.flags & 0x10:
            history.record({
                "timestamp": time.time(),
                "window_id": win32gui.GetForegroundWindow(),
                "actor": "human",
                "kind": "key_down" if msg in (0x100, 0x104) else "key_up",
                "vk": data.vkCode,
                "scan_code": data.scanCode,
            })
        return False  # Skip pynput callbacks; does not suppress OS input.

    listener = keyboard.Listener(win32_event_filter=observe)
    listener.start()
    listener.wait()
    return listener
