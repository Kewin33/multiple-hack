"""AC-09: cross-app path Chromium (demo inbox) -> native Linux editor (mousepad) in the same guest.

Checks on the real Cua Linux desktop:
* the recorder sees the focus change Chromium -> editor and attributes input (human vs. agent),
* the accessibility tree exposes the editor's text area,
* the executor path (dispatch markers + visible UI input) writes into the editor,
* the result is visible (read back via select-all + copy, i.e. through the UI).
Human input is SIMULATED (xdotool without dispatch markers = same XTEST path as the viewer).
Own demo dir and no copilot DB/port, so it can run next to other sessions.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from copilot.desktop import a11y  # noqa: E402
from copilot.desktop.session import ROOT, DesktopSession  # noqa: E402

HUMAN_TEXT = "Mara Lindqvist"
AGENT_TEXT = " / Nordlicht Werkstoffe GmbH"


def main():
    evs: list[dict] = []
    demo = ROOT / "out/demo_editor"
    demo.mkdir(parents=True, exist_ok=True)
    s = DesktopSession(on_event=evs.append, demo_dir=demo)
    res: dict = {}
    try:
        s.start()
        print("Installiere mousepad im Gast ...", flush=True)
        s.guest("sh", "-c", "apt-get update -qq >/dev/null 2>&1; DEBIAN_FRONTEND=noninteractive "
                "apt-get install -y -qq mousepad >/dev/null 2>&1; command -v mousepad", timeout=600)
        s.open_chromium("http://127.0.0.1:8080/inbox", app=True)
        s.place_window("Anfrageeingang", 0, 0, 600, 720)
        s._docker("exec", "-du", "cua", "-e", "HOME=/home/cua", "-e", "DISPLAY=:1", s.box, "mousepad")
        s.place_window("Mousepad", 600, 0, 600, 720)
        time.sleep(2)

        def human(cmd):
            s.guest("sh", "-c", f"DISPLAY=:1 xdotool {cmd}")

        # human: open record in Chromium, then type a value from it into the editor
        s.raise_window("Anfrageeingang")
        hit = a11y.find(s.a11y_tree(), "Angebot für Lagerregale", "link")
        x, y = a11y.center(hit[0])
        human(f"mousemove {x} {y} click 1")
        time.sleep(1.5)
        s.raise_window("Mousepad")
        time.sleep(0.8)
        tree = s.a11y_tree()
        texts = [n for n in a11y.nodes(tree) if n.get("role") in ("text", "text_field", "entry", "document_text")]
        res["editor_a11y_roles"] = sorted({n.get("role") for n in a11y.nodes(tree)})[:30]
        area = max(texts, key=lambda n: n["bounds"][2] * n["bounds"][3]) if texts else None
        res["editor_text_area"] = a11y.describe(area) if area else None
        ex, ey = a11y.center(area) if area else (900, 300)
        human(f"mousemove {ex} {ey} click 1")
        human(f"type --delay 60 '{HUMAN_TEXT}'")
        time.sleep(1)
        # agent: same path the executor uses (dispatch markers + cua do)
        r1 = s.dispatch("click", ex, ey)
        r2 = s.dispatch("key", "End")
        r3 = s.dispatch("type", AGENT_TEXT)
        res["dispatch_exit"] = [r1["exit"], r2["exit"], r3["exit"]]
        time.sleep(1.5)
        # read back through the UI: select all + copy, then the clipboard
        s.dispatch("hotkey", "ctrl+a")
        s.dispatch("hotkey", "ctrl+c")
        time.sleep(0.5)
        clip = s.guest("cua", "do", "--no-record", "clipboard", "get").strip()
        res["editor_content"] = clip
        res["content_ok"] = HUMAN_TEXT in clip and AGENT_TEXT.strip() in clip
        time.sleep(1)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    finally:
        s.stop()
    focus = [e.get("title") for e in evs if e["type"] == "window_focus" and e.get("title")]
    res["focus_sequence"] = [t for i, t in enumerate(focus) if i == 0 or t != focus[i - 1]]
    res["switch_chromium_to_editor"] = any("Anfrageeingang" in a and "Mousepad" in b
                                           for a, b in zip(res["focus_sequence"], res["focus_sequence"][1:]))
    res["origins"] = {f"{k[0]}/{k[1]}": v for k, v in Counter(
        (e["type"], e.get("origin")) for e in evs if e["type"] in ("button_press", "key_press")).items()}
    out = ROOT / "out/e2e"
    out.mkdir(parents=True, exist_ok=True)
    (out / "result_editor.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
