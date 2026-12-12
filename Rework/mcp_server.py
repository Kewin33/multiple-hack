"""FastMCP stdio server. stdout is reserved for MCP protocol messages."""

import math
from typing import Literal

import win32con
import win32gui
from fastmcp import FastMCP
from pynput import keyboard, mouse

from Rework.desktop import enable_dpi_awareness, list_windows

server = FastMCP("Rework desktop controls")


def target_window(window_id):
    if window_id <= 0 or not any(w["window_id"] == window_id for w in list_windows()):
        raise ValueError("Window is no longer available; inspect the next observation.")
    if win32gui.IsIconic(window_id):
        win32gui.ShowWindow(window_id, win32con.SW_RESTORE)
    if win32gui.GetForegroundWindow() != window_id:
        win32gui.SetForegroundWindow(window_id)
    if win32gui.GetForegroundWindow() != window_id:
        raise RuntimeError("Windows did not grant focus; no input was sent.")


@server.tool
def focus_window(window_id: int) -> dict:
    """Focus a window by its observed window_id."""
    target_window(window_id)
    return {"status": "focused", "window_id": window_id}


@server.tool
def click(window_id: int, x: float, y: float,
          button: Literal["left", "right", "middle"] = "left", count: int = 1) -> dict:
    """Click within a window. x/y are 0..1 fractions of its entire screenshot,
    NOT composite-image or desktop coordinates. count is 1 or 2."""
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in (x, y)) or count not in (1, 2):
        raise ValueError("Expected x/y in [0,1] and count 1 or 2.")
    target_window(window_id)
    left, top, right, bottom = win32gui.GetWindowRect(window_id)
    controller = mouse.Controller()
    controller.position = (
        left + round(x * (right - left - 1)),
        top + round(y * (bottom - top - 1)),
    )
    controller.click(getattr(mouse.Button, button), count)
    return {"status": "input_sent", "window_id": window_id}


@server.tool
def type_text(window_id: int, text: str) -> dict:
    """Type text into the focused control of an observed window."""
    if len(text) > 4000:
        raise ValueError("Send at most 4000 characters per call.")
    target_window(window_id)
    keyboard.Controller().type(text)
    return {"status": "input_sent", "window_id": window_id}


@server.tool
def press_keys(window_id: int, keys: list[str]) -> dict:
    """Press a key or chord, e.g. ['ctrl', 's'], ['enter'], ['alt', 'tab'].
    Names are pynput Key names or single characters."""
    if not 1 <= len(keys) <= 5:
        raise ValueError("Expected one to five keys.")
    resolved = []
    for key in keys:
        if len(key) == 1:
            resolved.append(key)
        elif key in keyboard.Key.__members__:
            resolved.append(keyboard.Key[key])
        else:
            raise ValueError(f"Unknown key name: {key}")
    target_window(window_id)
    controller = keyboard.Controller()
    pressed = []
    try:
        for key in resolved:
            controller.press(key)
            pressed.append(key)
    finally:
        for key in reversed(pressed):
            controller.release(key)
    return {"status": "input_sent", "window_id": window_id}


@server.tool
def scroll(window_id: int, dy: int, dx: int = 0) -> dict:
    """Scroll at the center of the observed window; positive dy scrolls up."""
    if abs(dx) > 20 or abs(dy) > 20:
        raise ValueError("At most 20 scroll steps per axis.")
    target_window(window_id)
    left, top, right, bottom = win32gui.GetWindowRect(window_id)
    controller = mouse.Controller()
    controller.position = ((left + right) // 2, (top + bottom) // 2)
    controller.scroll(dx, dy)
    return {"status": "input_sent", "window_id": window_id}


if __name__ == "__main__":
    enable_dpi_awareness()
    server.run(transport="stdio", show_banner=False, log_level="CRITICAL")
