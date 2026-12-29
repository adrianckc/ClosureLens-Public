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
from adapter import EngineAdapter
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

    @server.tool(
        structured_output=True,
        annotations=ToolAnnotations(
            readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
        ),
    )
    def exposureledger_demo_list() -> dict[str, Any]:
        """List the verified bundled ExposureLedger synthetic cases."""
        return adapters["exposureledger"].list_demos()

    @server.tool(
        structured_output=True,
        annotations=ToolAnnotations(
            readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
        ),
    )
    def exposureledger_review(demo: str) -> dict[str, Any]:
        """Replay one named synthetic demo with the pinned standalone engine; returns exact counts, routes, coverage-related outcomes and review evidence. Not proof of readership or approval to act."""
        return adapters["exposureledger"].analyze(demo)

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exposureledger", required=True, help="Trusted absolute standalone pinned checkout"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="soc-mcp-") as scratch:
        adapters = {"exposureledger": EngineAdapter("exposureledger", args.exposureledger, scratch)}
        create_server(adapters).run(transport="stdio")


if __name__ == "__main__":
    main()
