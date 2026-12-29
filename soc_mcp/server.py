"""Optional local stdio MCP server, synthetic samples only."""

import argparse
import os
import tempfile
from pathlib import Path
import sys
from typing import Any

# Allow -I launch while importing only this reviewed hub directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

# SDK and its dependencies must not read .env configuration.
for key in tuple(os.environ):
    if key.upper() not in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}:
        del os.environ[key]
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import Settings

Settings.model_config = {**Settings.model_config, "env_file": None}
from adapter import EngineAdapter, MANIFEST
from mcp.types import ToolAnnotations
from jsonschema import validate, ValidationError


class StrictMCP(FastMCP):
    async def list_tools(self):
        tools = await super().list_tools()
        for tool in tools:
            tool.inputSchema = {**tool.inputSchema, "additionalProperties": False}
        return tools

    async def call_tool(self, name, arguments):
        schema = next((tool.inputSchema for tool in await self.list_tools() if tool.name == name), None)
        if schema is None:
            raise ValueError("Unknown tool")
        try:
            validate(arguments, schema)
        except ValidationError:
            raise ValueError("Invalid tool arguments") from None
        return await super().call_tool(name, arguments)


def create_server(adapters):
    server = StrictMCP(
        "SOC Investigation Lab",
        instructions="Read-only synthetic exercises only. No operational approvals.",
    )

    descriptions = {
        "exposureledger": (
            "List the verified bundled ExposureLedger synthetic cases.",
            "Replay a named synthetic mailbox case, returning exact counts, routes, evidence and coverage-related outcomes. Not proof of readership or approval to act.",
        ),
        "blockimpact": (
            "List the verified bundled BlockImpact synthetic cases.",
            "Replay a named synthetic historical impact case, returning exact connection counts, affected endpoints, applications, critical assets, exceptions and uncertainty. Not a live lookup, forecast guarantee, block recommendation or firewall action.",
        ),
        "sightimpact": (
            "List the verified bundled SightImpact synthetic modeled scenarios (Python backend).",
            "Replay a named synthetic logging-cost and modeled detection-coverage scenario with the pinned default Python engine. Returns exact modeled HK-cent savings, capability changes, constraints and modeled alternative. No live telemetry, actual savings, coverage guarantee, or permission to disable logging.",
        ),
        "queuetwin": (
            "List the verified bundled QueueTwin synthetic modeled scenarios (original Python backend).",
            "Replay a named synthetic SOC queue and staffing scenario with the pinned default Python simulator. Returns exact modeled arrivals, completions, known SLA breaches, backlog and capacity alternatives. Not actual measured staffing, a performance guarantee, or approval to change staffing.",
        ),
    }
    annotations = ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    )

    def register(key):
        def demo_list() -> dict[str, Any]:
            return adapters[key].list_demos()

        def review(demo: str) -> dict[str, Any]:
            return adapters[key].analyze(demo)

        server.add_tool(
            demo_list,
            name=key + "_demo_list",
            description=descriptions[key][0],
            structured_output=True,
            annotations=annotations,
        )
        server.add_tool(
            review,
            name=key + "_review",
            description=descriptions[key][1],
            structured_output=True,
            annotations=annotations,
        )

    for key in adapters:
        register(key)

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in MANIFEST:
        parser.add_argument("--" + key, required=True, help="Trusted absolute standalone pinned checkout")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="soc-mcp-") as scratch:
        adapters = {key: EngineAdapter(key, getattr(args, key), scratch) for key in MANIFEST}
        create_server(adapters).run(transport="stdio")


if __name__ == "__main__":
    main()
