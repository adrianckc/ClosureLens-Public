"""Real MCP stdio sessions and exact parity against separately pinned standalone sources."""

import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from adapter import EngineAdapter, MANIFEST, verified_bytes, environment

HERE = Path(__file__).resolve().parent
ROOTS = {
    "exposureledger": Path(os.environ["SOC_MCP_EXPOSURE_CHECKOUT"]),
    "blockimpact": Path(os.environ["SOC_MCP_BLOCKIMPACT_CHECKOUT"]),
    "sightimpact": Path(os.environ["SOC_MCP_SIGHTIMPACT_CHECKOUT"]),
    "queuetwin": Path(os.environ["SOC_MCP_QUEUETWIN_CHECKOUT"]),
}
COUNTS = {"exposureledger": 4, "blockimpact": 5, "sightimpact": 4, "queuetwin": 4}
FIRST_METRICS = {
    "queuetwin": {"Scenario arrivals": 114, "Completed": 87, "Known breaches": 61, "Backlog": 27},
    "sightimpact": {
        "Monthly HK cents saved": 690320,
        "Capabilities lost": 5,
        "Critical lost": 2,
        "Alternative savings cents": 653318,
    },
    "exposureledger": {"Confirmed": 2, "Potential": 2, "Blocked": 2, "Unknown": 2},
    "blockimpact": {
        "Allowed connections": 112,
        "Distinct endpoints": 5,
        "Applications": 4,
        "Critical endpoints": 2,
    },
}


class HubTests(unittest.TestCase):
    def test_startup_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            for key, root in ROOTS.items():
                adapter = EngineAdapter(key, str(root), temp)
                self.assertEqual(len(adapter.demos), COUNTS[key])
                if key == "sightimpact":
                    self.assertFalse((adapter.snapshot / "indexed_optimizer.py").exists())
                    self.assertFalse((adapter.snapshot / "native_optimizer").exists())
                if key == "queuetwin":
                    self.assertFalse((adapter.snapshot / "scheduler.py").exists())
                    self.assertFalse((adapter.snapshot / "native_schedule").exists())
                with self.assertRaises(ValueError):
                    adapter.analyze("../some.json")
                with self.assertRaises(ValueError):
                    EngineAdapter(key, ".", temp)
            path = Path(temp) / "test.py"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verified_bytes(Path(temp), "test.py", "0" * 64)
        self.assertNotIn("GITHUB_TOKEN", environment())

    def test_tampered_pinned_source_and_demo_refused(self):
        for key in ("blockimpact", "sightimpact", "queuetwin"):
            with self.subTest(key=key):
                self.check_tamper(key)

    def check_tamper(self, key):
        root = ROOTS[key]
        spec = MANIFEST[key]
        with tempfile.TemporaryDirectory() as temp:
            clone = Path(temp) / "clone"
            clone.mkdir()
            shutil.copytree(root / ".git", clone / ".git")
            for relative in spec["sha256"]:
                dst = clone / relative
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / relative, dst)
            scratch = Path(temp) / "scratch"
            scratch.mkdir()
            EngineAdapter(key, str(clone), scratch)
            for i, relative in enumerate(("engine.py", next(iter(spec["demos"].values())))):
                path = clone / relative
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                failed = Path(temp) / f"failed-{i}"
                failed.mkdir()
                with self.assertRaisesRegex(ValueError, "integrity"):
                    EngineAdapter(key, str(clone), failed)
                path.write_bytes(original)

    def test_real_stdio(self):
        asyncio.run(self.exercise())

    async def exercise(self):
        with tempfile.TemporaryDirectory() as temp:
            # A malformed .env and hostile SDK settings must not affect startup.
            Path(temp, ".env").write_text("FASTMCP_PORT=not-a-port\n", encoding="utf-8")
            args = ["-I", "-B", str(HERE / "server.py")]
            for key, root in ROOTS.items():
                args.extend(["--" + key, str(root)])
            params = StdioServerParameters(
                command=sys.executable,
                args=args,
                cwd=temp,
                env={
                    "FASTMCP_PORT": "not-a-port",
                    "GITHUB_TOKEN": "synthetic-not-real",
                    "SIGHTIMPACT_OPTIMIZER": "rust",
                    "QUEUETWIN_ENGINE": "rust",
                },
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
                        {t.name for t in tools.tools},
                        {key + suffix for key in ROOTS for suffix in ("_demo_list", "_review")},
                    )
                    for key, root in ROOTS.items():
                        listing = await session.call_tool(key + "_demo_list", {})
                        self.assertFalse(listing.isError)
                        self.assertTrue(listing.structuredContent["synthetic_only"])
                        demos = MANIFEST[key]["demos"]
                        self.assertEqual(listing.structuredContent["demos"], list(demos))
                        self.assertEqual(listing.structuredContent["commit"], MANIFEST[key]["commit"])
                        for i, (name, relative) in enumerate(demos.items()):
                            result = await session.call_tool(key + "_review", {"demo": name})
                            self.assertFalse(result.isError)
                            reference = subprocess.check_output(
                                [
                                    sys.executable,
                                    "-I",
                                    "-B",
                                    "-c",
                                    "import sys,json; sys.path.insert(0,sys.argv[1]); from engine import analyze; print(json.dumps(analyze(json.load(open(sys.argv[2],encoding='utf-8'))),ensure_ascii=True))",
                                    str(root),
                                    str(root / relative),
                                ],
                                env=environment(),
                                timeout=15,
                            )
                            self.assertEqual(result.structuredContent, json.loads(reference))
                            if i == 0:
                                self.assertEqual(result.structuredContent["metrics"], FIRST_METRICS[key])
                        for invalid in (
                            {"demo": "../../private.json"},
                            {"demo": "https://invalid.example"},
                            {},
                            {"demo": 42},
                            {"demo": next(iter(demos)), "path": "private.json"},
                        ):
                            bad = await session.call_tool(key + "_review", invalid)
                            self.assertTrue(bad.isError)
                    for key in ROOTS:
                        other = next(k for k in ROOTS if k != key)
                        foreign = next(iter(MANIFEST[other]["demos"]))
                        self.assertTrue(
                            (await session.call_tool(key + "_review", {"demo": foreign})).isError
                        )


if __name__ == "__main__":
    unittest.main()
