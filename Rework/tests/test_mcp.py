import sys
import unittest

from agents.mcp import MCPServerStdio

from Rework.config import ROOT
from Rework.live import live_config


class StdioIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_server_discovery_schema_and_error_result(self):
        async with MCPServerStdio(
            params={"command": sys.executable, "args": ["-m", "Rework.mcp_server"],
                    "cwd": str(ROOT.parent)},
            client_session_timeout_seconds=20,
        ) as server:
            tools = await server.list_tools()
            self.assertEqual({tool.name for tool in tools}, {
                "focus_window", "click", "type_text", "press_keys", "scroll"
            })
            self.assertEqual(len(live_config(tools).tools[0].function_declarations), 5)
            result = await server.call_tool("focus_window", {"window_id": 0})
            self.assertTrue(result.model_dump(by_alias=True)["isError"])
