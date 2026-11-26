"""Phase 0 gate: prove the Flag Promote MCP server (mcp 2.3.0, stdio) handshakes
like a real client (Claude Code) would — spawn it as a subprocess over stdio,
initialize, list tools, and call the `health` tool. Prints a JSON verdict.

Run from the repo root with: uv run python infra/flagsmith/mcp_handshake.py
"""
import asyncio
import json
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main() -> int:
    params = StdioServerParameters(command=sys.executable, args=["-m", "flagpromote.server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            tools = await session.list_tools()
            names = [t.name for t in tools.tools]
            call = await session.call_tool("health", {})
            # structuredContent (2.x) or content text
            payload = getattr(call, "structuredContent", None)
            if payload is None and call.content:
                try:
                    payload = json.loads(call.content[0].text)
                except Exception:
                    payload = {"text": call.content[0].text}
            verdict = {
                "initialized": True,
                "server_name": init.server_info.name,
                "server_version": init.server_info.version,
                "protocol_version": init.protocol_version,
                "tools": names,
                "health_tool_result": payload,
            }
            ok = (init is not None and "health" in names
                  and isinstance(payload, dict) and payload.get("status") == "ok")
            verdict["handshake_ok"] = ok
            print(json.dumps(verdict, indent=2))
            return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
