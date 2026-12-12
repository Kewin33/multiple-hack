"""Host-side Cua/Docker desktop session (M0).

Starts one disposable Linux desktop from the pinned Cua image (same digest and
viewer pattern as ``starter/openai_first_run.py``), installs the guest recorder,
streams its JSONL events to the host and dispatches executor actions through
``guest/recorder/dispatch.py`` so every agent input carries a dispatch token.
Only the container created by this session is ever stopped.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PINNED_IMAGE = "ghcr.io/trycua/linux@sha256:a54f40c5d5153d7d93b401081282d0aadc143bfb4352ea4efe65a3b135a0ae01"
# docker/Dockerfile derives from the pinned image and adds a native editor (AC-09); opt in explicitly
IMAGE = os.environ.get("COPILOT_IMAGE") or PINNED_IMAGE
RESOLUTION = (1200, 750)


def find_cua_cli() -> str:
    cli = shutil.which("cua")
    if cli:
        return cli
    local = os.getenv("LOCALAPPDATA")
    if local and (Path(local) / "Programs/cua/bin/cua.exe").is_file():
        return str(Path(local) / "Programs/cua/bin/cua.exe")
    return str(Path.home() / ".local/bin/cua")


class DesktopSession:
    kind = "docker"
    resolution = RESOLUTION
    def __init__(self, interactive: bool = True, on_event=None, demo_dir: Path | None = None,
                 harness_token: str | None = None):
        self.interactive = interactive
        self.demo_dir = demo_dir
        self.harness_token = harness_token or secrets.token_hex(16)
        self.on_event = on_event or (lambda e: None)
        self.token = secrets.token_hex(24)
        self.box: str | None = None
        self.epoch = uuid.uuid4().hex[:12]  # new container == new desktop epoch
        self.viewer_url: str | None = None
        self._rec: subprocess.Popen | None = None
        self._reader: threading.Thread | None = None
        self._dispatch_n = 0

    # -- docker helpers
    def _docker(self, *args, timeout=300, input=None) -> bytes:
        return subprocess.check_output(["docker", *args], timeout=timeout, input=input)

    def guest(self, *args, user=None, timeout=120) -> str:
        u = ["-u", user] if user else []
        return self._docker("exec", *u, self.box, *args, timeout=timeout).decode()

    # -- lifecycle
    def start(self, url_file: Path | None = None):
        net = ["-p", "127.0.0.1::3211", "-e", "CUA_ENV_QUIC_PORT=0"]
        self.box = self._docker(
            "run", "-d", "--rm", *net,
            "-e", f"CUA_RESOLUTION={RESOLUTION[0]}x{RESOLUTION[1]}",
            "-e", "CUA_TELEMETRY=0",
            # the presence probe moves the idle pointer itself: no input we did not cause
            "-e", "CUA_SPACESD_CURSOR_PROBE=false",
            "-e", "CUA_ENV_TOKEN=" + self.token,
            # only the demo data dir is mounted; never memory, .env or provider keys
            *(["-v", f"{self.demo_dir.resolve()}:/data"] if self.demo_dir else []),
            IMAGE,
        ).decode().strip()
        for _ in range(60):
            if self.guest("sh", "-c", "test -S /tmp/.X11-unix/X1 && echo ready || true").strip():
                break
            time.sleep(1)
        else:
            raise RuntimeError("guest display not ready")
        self.guest("cua", "do", "--no-record", "switch", "url", "http://127.0.0.1:3211", "--token", self.token)
        self.guest("sh", "-c", "mkdir -p /opt/copilot /run/copilot && : > /run/copilot/dispatch.jsonl"
                   " && chmod 666 /run/copilot/dispatch.jsonl")
        for name in ("xi2_recorder.py", "provenance.py", "dispatch.py"):
            self._docker("cp", str(ROOT / "guest/recorder" / name), f"{self.box}:/opt/copilot/{name}")
        self._start_recorder()
        if self.demo_dir:
            self._start_demo_server()
        if url_file is not None:
            url_file.write_text(json.dumps({"box": self.box[:12], "epoch": self.epoch}))
        return self

    def _start_recorder(self):
        self._rec = subprocess.Popen(
            ["docker", "exec", "-e", "DISPLAY=:1", self.box, "python3", "-u", "/opt/copilot/xi2_recorder.py"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
        )

        def pump():
            for line in self._rec.stdout:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                ev["desktop_epoch"] = self.epoch
                ev["received_at_monotonic"] = time.monotonic()
                self.on_event(ev)

        self._reader = threading.Thread(target=pump, daemon=True)
        self._reader.start()

    def _start_demo_server(self):
        self.guest("sh", "-c", "mkdir -p /opt/copilot/demo_server /opt/copilot/demo_data")
        self._docker("cp", str(ROOT / "guest/demo_server/server.py"), f"{self.box}:/opt/copilot/demo_server/server.py")
        self._docker("cp", str(ROOT / "guest/demo_server/autocomplete.js"), f"{self.box}:/opt/copilot/demo_server/autocomplete.js")
        self._docker("cp", str(ROOT / "demo_data/seed.json"), f"{self.box}:/opt/copilot/demo_data/seed.json")
        self._docker("exec", "-d", "-e", "DEMO_HARNESS_TOKEN=" + self.harness_token, self.box,
                     "python3", "/opt/copilot/demo_server/server.py")
        for _ in range(30):
            if "ok" in self.guest("sh", "-c", "python3 -c \"import urllib.request as u;u.urlopen('http://127.0.0.1:8080/crm');print('ok')\" 2>/dev/null || true"):
                return
            time.sleep(0.5)
        raise RuntimeError("demo server not ready")

    def harness(self, path: str, method: str = "GET") -> dict:
        """Test-harness access to demo state (never used by analysis or executor)."""
        code = ("import urllib.request as u,sys;r=u.Request('http://127.0.0.1:8080'+sys.argv[1],method=sys.argv[2],"
                "headers={'X-Harness-Token':sys.argv[3]},data=b'' if sys.argv[2]=='POST' else None);"
                "print(u.urlopen(r).read().decode())")
        return json.loads(self.guest("python3", "-c", code, path, method, self.harness_token))

    def open_chromium(self, url: str, kiosk: bool = False, app: bool = False):
        target = ["--app=" + url] if app else [url]
        self._docker("exec", "-du", "cua", "-e", "HOME=/home/cua", self.box, "chromium",
                     *(["--kiosk"] if kiosk else []), "--no-first-run", "--force-renderer-accessibility",
                     "--disable-session-crashed-bubble", "--force-device-scale-factor=1",
                     "--disable-features=Translate", "--password-store=basic",
                     "--user-data-dir=/tmp/copilot-profile", *target)

    def place_window(self, title_part: str, x: int, y: int, w: int, h: int, tries: int = 40):
        for _ in range(tries):
            wid = self.guest("sh", "-c", f"DISPLAY=:1 xdotool search --name '{title_part}' 2>/dev/null | tail -1").strip()
            if wid:
                self.guest("sh", "-c", f"DISPLAY=:1 xdotool windowsize {wid} {w} {h} windowmove {wid} {x} {y}")
                return wid
            time.sleep(0.5)
        raise RuntimeError(f"window not found: {title_part}")

    def raise_window(self, title_part: str) -> bool:
        out = self.guest("sh", "-c", f"DISPLAY=:1 xdotool search --name '{title_part}' 2>/dev/null | tail -1").strip()
        if out:
            self.guest("sh", "-c", f"DISPLAY=:1 xdotool windowactivate {out} 2>/dev/null || true")
        return bool(out)

    # -- observation helpers (read-only)
    def screenshot(self) -> bytes:
        out = self.guest("cua", "do", "--no-record", "screenshot", timeout=60)
        path = next((w for w in out.replace("\n", " ").split() if w.endswith(".png")), None)
        if not path:
            raise RuntimeError("screenshot path missing: " + out[:200])
        data = self._docker("exec", self.box, "cat", path, timeout=60)
        self._docker("exec", self.box, "rm", "-f", path)
        return data

    def a11y_tree(self, window: str | None = None) -> dict:
        args = ["a11y", "tree", "--json"] + (["--window", window] if window else [])
        try:
            return json.loads(self.guest("cua", "do", "--no-record", *args, timeout=30))
        except (subprocess.CalledProcessError, ValueError):
            return {}

    def window_id(self, title_part: str) -> str | None:
        """Cua window target for a title fragment, without changing focus."""
        try:
            out = self.guest("cua", "do", "--no-record", "window", "ls", timeout=30)
        except subprocess.CalledProcessError:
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
        try:
            data = json.loads(self.guest("cua", "do", "--no-record", "window", "ls", "--json", timeout=30))
        except (subprocess.CalledProcessError, ValueError):
            return []
        return data if isinstance(data, list) else data.get("windows", [])

    def copy_in(self, src: Path, dest: str):
        self._docker("cp", str(src), f"{self.box}:{dest}")

    def open_viewer(self) -> str:
        cli = find_cua_cli()
        env = {**os.environ, "CUA_TELEMETRY": "0"}
        address = self._docker("port", self.box, "3211/tcp").decode().split()[0]
        name = "copilot-" + self.box[:12]
        subprocess.run([cli, "do", "switch", "url", "http://" + address, "--token", self.token, "--as", name],
                       check=True, stdout=subprocess.DEVNULL, env=env, timeout=60)
        link = subprocess.check_output([cli, "sb", "view", name, "--files", "none", "--no-open"],
                                       env=env, text=True, timeout=60)
        self.viewer_url = next(w for w in link.split() if w.startswith("http"))
        return self.viewer_url

    # -- executor path (only called by the approved executor)
    def dispatch(self, op: str, *args) -> dict:
        self._dispatch_n += 1
        token = f"{self.epoch}-{self._dispatch_n}-{secrets.token_hex(4)}"
        out = self._docker("exec", self.box, "python3", "/opt/copilot/dispatch.py", token, op,
                           *map(str, args), timeout=60).decode().strip().splitlines()
        return json.loads(out[-1])

    def active_title(self) -> str:
        return self.guest("sh", "-c", "DISPLAY=:1 xdotool getactivewindow getwindowname 2>/dev/null || true").strip()

    def stop(self):
        if self._rec and self._rec.poll() is None:
            self._rec.terminate()
        if self.box:
            subprocess.run(["docker", "stop", self.box], capture_output=True, timeout=60)
            self.box = None
