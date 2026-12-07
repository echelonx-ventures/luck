#!/usr/bin/env python3
"""Runnable entry point for the Astrologer Marketplace MCP server.

Usage:
    python -m apps.astrologer_marketplace.run_mcp_server

This starts a stdio-based MCP server that exposes astrologer search,
booking, scheduling and review tools.  It connects to the database using
the same :func:`core.database.async_session` factory as the main app.
"""

import asyncio
from pathlib import Path
import sys

# Ensure the backend root is on sys.path (when invoked from the app folder)
backend_root = Path(__file__).resolve().parent.parent.parent
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))


async def main():
    from apps.astrologer_marketplace.mcp_server import run_mcp_server

    print("Starting Luck MCP server (stdio transport)...", file=sys.stderr)
    await run_mcp_server()


if __name__ == "__main__":
    asyncio.run(main())