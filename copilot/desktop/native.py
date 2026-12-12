"""Native Linux-X11 desktop backend (no Docker, no Cua daemon).

Same interface as ``DesktopSession`` so that capture, observer, gate and executor do not
change. Runs on the user's own X11 session (not Wayland). Input attribution:
* physical devices (mouse/keyboard) -> human, the recorder reports them as such;
* executor input goes through XTEST (``xdotool``) and is attributed via dispatch markers.

Screenshot and accessibility come from optional tools: ``xwd``/``convert`` (or ``import``)
for pixels and ``cua`` for the accessibility tree. Without them capture reports gaps;
nothing is guessed. Default on Linux. Synthetic data only.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESOLUTION = (0, 0)  # filled from xdpyinfo / xrandr at start
DEMO_PORT = 8080


def _have(*tools: str) -> bool:
    return all(shutil.which(t) for t in tools)


class NativeDesktop:
    kind = "native"

    def __init__(self, interactive: bool = True, on_event=None, demo_dir: Path | None = None,
                 harness_token: str | None = None):
        if not os.environ.get("DISPLAY") or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
            raise RuntimeError("Native mode requires Linux X11. Use an X11 session or set COPILOT_DESKTOP=docker.")
        self.on_event = on_event or (lambda e: None)
        self.demo_dir = demo_dir
        self.demo_url = f"http://127.0.0.1:{DEMO_PORT}"
        self.harness_token = harness_token or secrets.token_hex(16)
        self.epoch = uuid.uuid4().hex[:12]
        self.display = os.environ["DISPLAY"]
        self.box = f"native-{self.display}"
        self.viewer_url = None  # the user's own screen is the viewer
        self.resolution = RESOLUTION
        self._rec: subprocess.Popen | None = None
        self._demo: subprocess.Popen | None = None
        self._browsers: list[subprocess.Popen] = []
        self._tmp = Path(tempfile.mkdtemp(prefix="copilot-native-"))
        self._dispatch_n = 0
        self.log = self._tmp / "dispatch.jsonl"
        self.log.write_text("")

    # -- helpers
    def guest(self, *args, user=None, timeout=120) -> str:
        """Run a shell command on this X11 session (same call shape as the Docker backend)."""
        if args and args[0] == "sh" and len(args) >= 3 and args[1] == "-c":
            cmd = ["sh", "-c", args[2]]
        else:
            cmd = list(args)
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout

    def _cua(self, *args, timeout=60) -> str:
        if not shutil.which("cua"):
            raise RuntimeError("cua CLI not installed (needed for accessibility and screenshots in native mode)")
        return subprocess.check_output(["cua", "do", "--no-record", *args], text=True, timeout=timeout)

    # -- lifecycle
    def start(self, url_file: Path | None = None):
        if not _have("xdotool"):
            raise RuntimeError("native mode needs xdotool")
        self.resolution = self._screen_size()
        env = {**os.environ, "COPILOT_DISPATCH": "xdotool", "COPILOT_DISPATCH_LOG": str(self.log)}
        self._env = env
        self._rec = subprocess.Popen(["python3", "-u", str(ROOT / "guest/recorder/xi2_recorder.py"),
                                      "--dispatch-log", str(self.log), "--native"],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")

        def pump():
            for line in self._rec.stdout:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                ev["desktop_epoch"] = self.epoch
                ev["received_at_monotonic"] = time.monotonic()
                self.on_event(ev)

        threading.Thread(target=pump, daemon=True).start()
        if self.demo_dir:
            self._start_demo_server()
        if url_file is not None:
            url_file.write_text(json.dumps({"box": self.box, "epoch": self.epoch, "kind": "native"}))
        return self

    def _screen_size(self) -> tuple[int, int]:
        try:
            out = subprocess.check_output(["xdpyinfo"], text=True, timeout=10)
            dims = next(l for l in out.splitlines() if "dimensions:" in l).split()[1]
            w, h = dims.split("x")
            return int(w), int(h)
        except Exception:
            return (0, 0)

    def _start_demo_server(self):
        self.demo_dir.mkdir(parents=True, exist_ok=True)
        # A local service may already own 8080. Never send the harness token to it.
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", DEMO_PORT))
            except OSError:
                probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.demo_url = f"http://127.0.0.1:{port}"
        self._demo = subprocess.Popen(["python3", str(ROOT / "guest/demo_server/server.py")],
                                      env={**os.environ, "DEMO_DATA_DIR": str(self.demo_dir),
                                           "DEMO_SEED": str(ROOT / "demo_data/seed.json"),
                                           "DEMO_HARNESS_TOKEN": self.harness_token, "DEMO_PORT": str(port)},
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            if self._demo.poll() is not None:
                raise RuntimeError("Native demo server exited during startup")
            try:
                urllib.request.urlopen(f"{self.demo_url}/crm", timeout=1)
                return
            except Exception:
                time.sleep(0.5)
        raise RuntimeError("demo server not ready")

    def harness(self, path: str, method: str = "GET") -> dict:
        req = urllib.request.Request(f"{self.demo_url}{path}", method=method,
                                     headers={"X-Harness-Token": self.harness_token},
                                     data=b"" if method == "POST" else None)
        return json.loads(urllib.request.urlopen(req, timeout=10).read())

    def open_chromium(self, url: str, kiosk: bool = False, app: bool = False):
        exe = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
        if not exe:
            raise RuntimeError("no chromium found")
        target = ["--app=" + url] if app else [url]
        profile = self._tmp / "profile"
        browser = subprocess.Popen([exe, *(["--kiosk"] if kiosk else []), "--no-first-run",
                                          "--force-renderer-accessibility",
                                          "--disable-session-crashed-bubble", "--force-device-scale-factor=1",
                                          f"--user-data-dir={profile}", *target],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        self._browsers.append(browser)

    def _wid(self, title_part: str) -> str:
        matches = subprocess.run(["xdotool", "search", "--name", title_part],
                                 capture_output=True, text=True).stdout.splitlines()
        return matches[-1] if matches else ""

    def place_window(self, title_part: str, x: int, y: int, w: int, h: int, tries: int = 40):
        for _ in range(tries):
            wid = self._wid(title_part)
            if wid:
                subprocess.run(["xdotool", "windowsize", wid, str(w), str(h), "windowmove", wid, str(x), str(y)])
                return wid
            time.sleep(0.5)
        raise RuntimeError(f"window not found: {title_part}")

    def raise_window(self, title_part: str) -> bool:
        wid = self._wid(title_part)
        if wid:
            subprocess.run(["xdotool", "windowactivate", wid], capture_output=True)
        return bool(wid)

    def screenshot(self) -> bytes:
        png = self._tmp / "shot.png"
        if shutil.which("import"):
            subprocess.run(["import", "-window", "root", str(png)], check=True, timeout=30)
        elif shutil.which("xwd") and shutil.which("convert"):
            xwd = self._tmp / "shot.xwd"
            subprocess.run(["xwd", "-root", "-silent", "-out", str(xwd)], check=True, timeout=30)
            subprocess.run(["convert", str(xwd), str(png)], check=True, timeout=30)
        else:
            raise RuntimeError("native screenshot needs ImageMagick (import/convert) or xwd")
        return png.read_bytes()

    def a11y_tree(self, window: str | None = None) -> dict:
        try:
            return json.loads(self._cua("a11y", "tree", "--json", *(["--window", window] if window else [])))
        except (RuntimeError, subprocess.CalledProcessError, ValueError):
            return {}

    def window_id(self, title_part: str) -> str | None:
        try:
            out = self._cua("window", "ls")
        except (RuntimeError, subprocess.CalledProcessError):
            return None
        for line in out.splitlines():
            parts = line.split()
            if parts and parts[0].startswith("target-") and title_part.lower() in line.lower():
                return parts[0]
        return None

    def a11y_tree_for(self, title_part: str) -> dict:
        wid = self.window_id(title_part)
        return self.a11y_tree(wid) if wid else {}

    def windows(self) -> list[dict]:
        out = subprocess.run(["sh", "-c", "wmctrl -l 2>/dev/null || true"], capture_output=True, text=True).stdout
        return [{"title": l.split(None, 3)[-1]} for l in out.splitlines() if l.strip()]

    def copy_in(self, src: Path, dest: str):
        pass  # native: the demo page is served from the demo server; nothing to copy

    def open_viewer(self) -> str:
        return ""  # the user's own screen is the viewer

    # -- executor path
    def dispatch(self, op: str, *args) -> dict:
        self._dispatch_n += 1
        token = f"{self.epoch}-{self._dispatch_n}-{secrets.token_hex(4)}"
        r = subprocess.run(["python3", str(ROOT / "guest/recorder/dispatch.py"), token, op, *map(str, args)],
                           capture_output=True, text=True, timeout=60, env=self._env)
        line = (r.stdout or "").strip().splitlines()
        return json.loads(line[-1]) if line else {"token": token, "op": op, "exit": r.returncode, "output": r.stderr[-300:]}

    def active_title(self) -> str:
        return subprocess.run(["sh", "-c", "xdotool getactivewindow getwindowname 2>/dev/null || true"],
                              capture_output=True, text=True).stdout.strip()

    def stop(self):
        for p in (self._rec, self._demo, *self._browsers):
            if p and p.poll() is None:
                p.terminate()
        shutil.rmtree(self._tmp, ignore_errors=True)
