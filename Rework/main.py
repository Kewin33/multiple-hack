"""Run with python Rework/main.py, from any working directory."""

import argparse
import asyncio
import math
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.mcp import MCPServerStdio
from google import genai

from Rework.config import ROOT, Settings
from Rework.console import LiveOutput
from Rework.desktop import KeyHistory, enable_dpi_awareness, start_keyboard
from Rework.live import ToolBridge, live_config, run_session


async def run(settings, check=False, duration=None, verbose=False):
    view = LiveOutput(enabled=verbose, secrets=[settings.api_key])
    enable_dpi_awareness()
    view.event("CONNECTING", service="FastMCP")
    async with MCPServerStdio(
        name="Rework desktop",
        params={
            "command": sys.executable,
            "args": ["-m", "Rework.mcp_server"],
            "cwd": str(ROOT.parent),
        },
        client_session_timeout_seconds=20,
        max_retry_attempts=0,
    ) as server:
        tools = await server.list_tools()
        if not tools:
            raise RuntimeError("FastMCP did not expose any tools.")
        view.event("CONNECTED", service="FastMCP", tools=[tool.name for tool in tools])
        view.event("CONNECTING", service="Gemini", model=settings.model)
        async with genai.Client(api_key=settings.api_key).aio as client:
            async with client.live.connect(
                model=settings.model, config=live_config(tools, verbose=verbose)
            ) as session:
                if not session.setup_complete:
                    raise RuntimeError("Gemini did not acknowledge Live session setup.")
                view.event("CONNECTED", service="Gemini", model=settings.model)
                if check:
                    print(f"Connected to {settings.model}; {len(tools)} FastMCP tools available.")
                    return
                history = KeyHistory()
                listener = start_keyboard(history)
                try:
                    print(
                        f"Rework active: {settings.model}, interval {settings.interval}s. "
                        "Sending window images and keys. Ctrl+C to stop.",
                        file=sys.stderr,
                    )
                    view.event("OBSERVING", interval_seconds=settings.interval,
                               note="FRAME means input sent; MODEL/TOOL means model output.")
                    bridge = ToolBridge(server, {tool.name for tool in tools}, history, view=view)
                    await run_session(session, bridge, history, settings.interval, duration)
                finally:
                    listener.stop()
                    listener.join(timeout=2)
                    view.event("STOPPED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Check Gemini and MCP connections without recording or controlling the desktop.")
    parser.add_argument("--duration", type=float, help="Stop after this many seconds.")
    parser.add_argument("--verbose", action="store_true",
                        help="Show live frame status, public model replies, tool calls and results.")
    args = parser.parse_args()
    if args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0):
        parser.error("--duration must be finite and positive")
    settings = None
    try:
        settings = Settings.load()
        asyncio.run(run(settings, args.check, args.duration, args.verbose))
    except KeyboardInterrupt:
        pass
    except Exception as error:
        detail = str(error)
        if settings:
            detail = detail.replace(settings.api_key, "[redacted]")
        print(f"Rework failed: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
