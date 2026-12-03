"""Ask a question with the ERP reached ONLY through the MCP server — the way a real D365 ERP MCP server would be used.

    python scripts\\ask_via_mcp.py "Why is INV-1213 on hold?" --provider foundry
"""

import argparse
import asyncio
import os
import sys
import time

from dotenv import load_dotenv

from agent_framework import MCPStdioTool

from ap_investigator.security import Principal
from ap_investigator.workflow import investigate


async def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--provider", choices=["scripted", "ollama", "foundry"], default=None)
    args = parser.parse_args()

    # Start the MCP server as its own program. To use a different ERP (e.g. a real D365 environment),
    # this is the only part that would change: which MCP server to connect to.
    erp = MCPStdioTool(name="erp", command=sys.executable, args=["-m", "erp_mcp_server.server"],
                       env=dict(os.environ), load_prompts=False)
    async with erp:
        print(f"Connected to MCP server '{erp.name}'. Tools offered: {sorted(f.name for f in erp.functions)}")
        start = time.perf_counter()
        out = await investigate(args.question, Principal.of("ervisa", "AP.Clerk"), provider=args.provider, tools=[erp])

    print(f"\nStatus: {out.status}   |   review rounds: {out.review_rounds}   |   "
          f"tool calls: {len(out.tool_calls)}   |   {time.perf_counter() - start:.1f} s")
    print(f"Tool calls (all through MCP): {out.tool_calls}\n")
    print(out.message)


if __name__ == "__main__":
    asyncio.run(main())