"""Run real MCP stdio sessions against the pinned standalone source."""

import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from adapter import EngineAdapter, MANIFEST, verified_bytes, environment

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ["SOC_MCP_EXPOSURE_CHECKOUT"])


class HubTests(unittest.TestCase):
    def test_startup_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            adapter = EngineAdapter("exposureledger", str(ROOT), temp)
            self.assertEqual(len(adapter.demos), 4)
            with self.assertRaises(ValueError):
                adapter.analyze("../some.json")
            path = Path(temp) / "test.py"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verified_bytes(Path(temp), "test.py", "0" * 64)
            with self.assertRaises(ValueError):
                EngineAdapter("exposureledger", ".", temp)
        self.assertNotIn("GITHUB_TOKEN", environment())

    def test_real_stdio(self):
        asyncio.run(self.exercise())

    async def exercise(self):
        with tempfile.TemporaryDirectory() as temp:
            # A malformed .env and hostile SDK settings must not affect startup.
            Path(temp, ".env").write_text("FASTMCP_PORT=not-a-port\n", encoding="utf-8")
            params = StdioServerParameters(
                command=sys.executable,
                args=["-I", "-B", str(HERE / "server.py"), "--exposureledger", str(ROOT)],
                cwd=temp,
                env={"FASTMCP_PORT": "not-a-port", "GITHUB_TOKEN": "synthetic-not-real"},
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertTrue(
                        all(
                            t.annotations.readOnlyHint and t.inputSchema["additionalProperties"] is False
                            for t in tools.tools
                        )
                    )
                    self.assertEqual(
                        {t.name for t in tools.tools}, {"exposureledger_demo_list", "exposureledger_review"}
                    )
                    listing = await session.call_tool("exposureledger_demo_list", {})
                    self.assertFalse(listing.isError)
                    self.assertTrue(listing.structuredContent["synthetic_only"])
                    for name, relative in MANIFEST["exposureledger"]["demos"].items():
                        result = await session.call_tool("exposureledger_review", {"demo": name})
                        self.assertFalse(result.isError)
                        reference = subprocess.check_output(
                            [
                                sys.executable,
                                "-I",
                                "-B",
                                "-c",
                                "import sys,json; sys.path.insert(0,sys.argv[1]); from engine import analyze; print(json.dumps(analyze(json.load(open(sys.argv[2],encoding='utf-8'))),ensure_ascii=True))",
                                str(ROOT),
                                str(ROOT / relative),
                            ],
                            env=environment(),
                            timeout=15,
                        )
                        self.assertEqual(result.structuredContent, json.loads(reference))
                    for args in (
                        {"demo": "../../private.json"},
                        {"demo": "https://invalid.example"},
                        {},
                        {"demo": 42},
                        {"demo": "01 Finance mailbox", "path": "private.json"},
                    ):
                        bad = await session.call_tool("exposureledger_review", args)
                        self.assertTrue(bad.isError)


if __name__ == "__main__":
    unittest.main()
