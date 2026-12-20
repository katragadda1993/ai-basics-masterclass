"""Read-only MCP SDK v2 compatibility probe.

This experiment deliberately discovers metadata only. It never invokes tools.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from typing import Any

from jsonschema import Draft202012Validator
from mcp import Client, StdioServerParameters


def schema_fingerprint(tools: list[Any]) -> str:
    catalog = [
        {
            "name": tool.name,
            "input_schema": tool.input_schema,
        }
        for tool in sorted(tools, key=lambda item: item.name)
    ]
    encoded = json.dumps(catalog, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


async def inspect(args: argparse.Namespace) -> dict[str, Any]:
    server: str | StdioServerParameters
    if args.endpoint:
        server = args.endpoint
    else:
        server = StdioServerParameters(command=args.command, args=args.arg)

    async with asyncio.timeout(args.timeout):
        async with Client(server) as client:
            tools_result = await client.list_tools()
            tools = tools_result.tools
            invalid: list[dict[str, str]] = []
            for tool in tools:
                try:
                    Draft202012Validator.check_schema(tool.input_schema)
                except Exception as exc:  # schema validation errors are data, not probe crashes
                    invalid.append({"tool": tool.name, "error": type(exc).__name__})

            capabilities = client.server_capabilities
            resources = await client.list_resources() if capabilities.resources else None
            prompts = await client.list_prompts() if capabilities.prompts else None
            info = client.server_info
            return {
                "probe": "mcp-sdk-v2-readonly",
                "protocol_version": client.protocol_version,
                "server_name": info.name if info else None,
                "capabilities": {
                    "tools": capabilities.tools is not None,
                    "resources": capabilities.resources is not None,
                    "prompts": capabilities.prompts is not None,
                },
                "counts": {
                    "tools": len(tools),
                    "resources": len(resources.resources) if resources else 0,
                    "prompts": len(prompts.prompts) if prompts else 0,
                },
                "tool_schema_fingerprint": schema_fingerprint(tools),
                "invalid_tool_schemas": invalid,
            }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    transport = parser.add_mutually_exclusive_group(required=True)
    transport.add_argument("--endpoint", help="MCP Streamable HTTP endpoint")
    transport.add_argument("--command", help="Local stdio server executable")
    parser.add_argument("--arg", action="append", default=[], help="stdio argument (repeatable)")
    parser.add_argument("--timeout", type=float, default=15.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.timeout <= 0:
        print("timeout must be positive", file=sys.stderr)
        return 2
    try:
        result = asyncio.run(inspect(args))
    except TimeoutError:
        print(json.dumps({"error": "probe_timeout"}))
        return 3
    except Exception as exc:
        # Exception messages may contain endpoint or transport details; emit only the type.
        print(json.dumps({"error": type(exc).__name__}))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 4 if result["invalid_tool_schemas"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
