"""Workflow Copilot CLI: `uv run python -m copilot`.

Starts native Linux X11 or a Cua Docker desktop with the demo apps, the guest recorder,
the observer (Gemini standard API), the notification gate, the approval service,
the executor and the local dashboard. Synthetic data only.
"""

import argparse
import sys
import threading
import webbrowser

import uvicorn

from copilot.api.server import build_app
from copilot.core import Core


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--no-open", action="store_true", help="do not open viewer/dashboard in the browser")
    p.add_argument("--scenario", choices=["a", "b"], default="a")
    p.add_argument("--background", action="store_true", help="no Enter prompt; stop by creating out/STOP")
    a = p.parse_args()
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    core = Core()
    native = core.settings.desktop_kind == "native"
    if native:
        print("Native Linux X11: recording this display. Use synthetic data only. Pause from the dashboard.", flush=True)
    else:
        print("Starting Docker/Cua desktop ...", flush=True)
    core.start(open_viewer=not native, scenario=a.scenario)
    app = build_app(core)
    port = core.settings.port
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    dash = f"http://127.0.0.1:{port}/api/v1/auth?code={core.bootstrap_code}"
    if core.viewer_url:
        print(f"Linux-Desktop (Viewer): {core.viewer_url}")
    print(f"Copilot-Dashboard:      {dash}")
    print(f"Modell: {core.settings.model_provider}/{core.settings.model_name} · Telemetrie: {core.telemetry.status()['error'] or 'Langfuse aktiv'}")
    if not a.no_open:
        if core.viewer_url:
            webbrowser.open(core.viewer_url)
        webbrowser.open(dash)
    stop_file = core.settings.data_dir / "STOP"
    stop_file.unlink(missing_ok=True)
    try:
        if not a.background and sys.stdin and sys.stdin.isatty():
            input("Enter beendet die Sitzung (Gedächtnis bleibt erhalten).\n")
        else:  # background: stop by creating out/STOP
            print(f"Beenden: Datei {stop_file} anlegen.", flush=True)
            import time
            while not stop_file.exists():
                time.sleep(0.5)
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        print("Stoppe ...", flush=True)
        server.should_exit = True
        core.stop()


if __name__ == "__main__":
    main()
