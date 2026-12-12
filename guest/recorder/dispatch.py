#!/usr/bin/env python3
"""Executor-side dispatch inside the guest: marker, Cua action, marker.

Usage: dispatch.py TOKEN OP [ARGS...]   e.g.  dispatch.py t-1 click 300 200
Writes begin/end markers to the recorder's dispatch log around ``cua do OP ARGS``
so the recorder attributes exactly this input to the agent (guest clock, one stream).
Prints one JSON result line; exit code mirrors ``cua do``.
"""

import json
import subprocess
import sys

import os

LOG = os.environ.get("COPILOT_DISPATCH_LOG", "/run/copilot/dispatch.jsonl")
# "cua": Cua daemon in the guest (Docker). "xdotool": native X11 session (same XTEST path).
BACKEND = os.environ.get("COPILOT_DISPATCH", "cua")
POINTER_OPS = {"click", "dclick", "move", "scroll"}


def xdotool_cmd(op, args):
    """Native X11 translation of the few dispatched operations (XTEST = agent input)."""
    if op == "click":
        return ["sh", "-c", f"xdotool mousemove {args[0]} {args[1]} sleep 0.15 click 1"]
    if op == "dclick":
        return ["sh", "-c", f"xdotool mousemove {args[0]} {args[1]} sleep 0.15 click --repeat 2 --delay 120 1"]
    if op == "type":
        return ["xdotool", "type", "--delay", "15", "--", " ".join(args)]
    if op in ("key", "hotkey"):
        return ["xdotool", "key", "--", "+".join(args) if op == "hotkey" else args[0]]
    if op == "scroll":
        btn = {"up": "4", "down": "5", "left": "6", "right": "7"}.get(args[0], "5")
        return ["xdotool", "click", btn]
    raise ValueError(f"unsupported native op: {op}")


def mark(m):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(m) + "\n")
        fh.flush()


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    token, op, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    begin = {"token": token, "phase": "begin", "op": op}
    if op in POINTER_OPS and len(args) >= 2 and args[0].lstrip("-").isdigit():
        begin.update(x=int(args[0]), y=int(args[1]))
    elif op in ("type", "key", "hotkey") and args:
        begin["text"] = " ".join(args)  # expected keys; recorder matches them exactly
    mark(begin)
    try:
        cmd = ["cua", "do", "--no-record", op, *args]
        if BACKEND == "xdotool":
            cmd = xdotool_cmd(op, args)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        code, out = r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        code, out = 124, "timeout"
    finally:
        mark({"token": token, "phase": "end"})
    print(json.dumps({"token": token, "op": op, "exit": code, "output": out[-300:]}))
    sys.exit(code)


if __name__ == "__main__":
    main()
