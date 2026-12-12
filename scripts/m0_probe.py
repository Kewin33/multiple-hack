"""M0 probe: interactive Cua desktop + guest recorder + executor dispatch.

Writes the viewer URL to out/m0/viewer.txt and every recorder event to
out/m0/events.jsonl. Executor actions are read from out/m0/cmd.txt, one per line:
``click X Y`` | ``type TEXT`` | ``key NAME`` | ``stop``. Synthetic data only.
"""

import json
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from copilot.desktop.session import ROOT, DesktopSession  # noqa: E402

OUT = ROOT / "out/m0"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    events = (OUT / "events.jsonl").open("w", encoding="utf-8")
    cmd = OUT / "cmd.txt"
    cmd.write_text("")

    def on_event(e):
        events.write(json.dumps(e, ensure_ascii=False) + "\n")
        events.flush()

    s = DesktopSession(on_event=on_event)
    try:
        s.start(url_file=OUT / "session.json")
        case = json.loads((ROOT / "app/purchase/cases.json").read_text())[-1]
        with TemporaryDirectory() as tmp:
            desk = Path(tmp) / "desk.html"
            desk.write_text((ROOT / "app/purchase/desk.html").read_text()
                            .replace("/*CASE*/ null", json.dumps(case).replace("<", r"<")))
            s.copy_in(desk, "/tmp/desk.html")
        s.open_chromium("file:///tmp/desk.html")
        url = s.open_viewer()
        (OUT / "viewer.txt").write_text(url)
        print("viewer ready", flush=True)
        done = 0
        while True:
            lines = cmd.read_text().splitlines()
            for line in lines[done:]:
                done += 1
                parts = line.split(" ", 1)
                if parts[0] == "stop":
                    return
                if parts[0] == "click":
                    x, y = parts[1].split()
                    r = s.dispatch("click", x, y)
                elif parts[0] in ("type", "key"):
                    r = s.dispatch(parts[0], parts[1])
                else:
                    continue
                print("dispatch", json.dumps(r), flush=True)
            time.sleep(0.2)
    finally:
        s.stop()
        events.close()


if __name__ == "__main__":
    main()
