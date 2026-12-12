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
IMAGE = "ghcr.io/trycua/linux@sha256:a54f40c5d5153d7d93b401081282d0aadc143bfb4352ea4efe65a3b135a0ae01"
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
    def __init__(self, interactive: bool = True, on_event=None):
        self.interactive = interactive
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

    def open_chromium(self, url: str, kiosk: bool = False):
        self._docker("exec", "-du", "cua", "-e", "HOME=/home/cua", self.box, "chromium",
                     *(["--kiosk"] if kiosk else []), "--no-first-run",
                     "--disable-session-crashed-bubble", "--force-device-scale-factor=1",
                     "--user-data-dir=/tmp/copilot-profile", url)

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
