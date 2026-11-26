"""MCP server skeleton for Flag Promote (stdio transport, mcp SDK 2.3.0).

Phase 0: this is a walking-skeleton handshake target — it exposes a single
read-only `health` tool so a client (Claude Code, Codex, or the in-memory test
client) can initialize and list tools. Real verbs (plan/approve/apply/verify/undo)
are layered on in later phases over the shared core library.
"""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("flag-promote", description="Governed environment promotion for Flagsmith.")


@mcp.tool()
def health() -> dict:
    """Report that the Flag Promote server is alive and which version it is.

    Read-only; takes no arguments. Used for the Phase 0 handshake check.
    """
    from flagpromote import __version__

    return {"status": "ok", "server": "flag-promote", "version": __version__}


def main() -> None:
    """Entry point for `python -m flagpromote.server` / stdio launch."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
