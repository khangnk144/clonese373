"""A plain MCP client, independent of the project's host code, talking to ielts-bank over HTTP.

Start the server first (see docs/uc11-mcp-bank.md), then:
  MCP_BANK_URL=http://127.0.0.1:8765/mcp MCP_BANK_TOKEN=<token> \
      uv run python scripts/mcp_external_client_demo.py [skill]
It lists the tools this token may use, searches items and tries submit_item. A learner or agent
token is refused on submit_item; a teacher token queues the proposal as pending_human_review."""

import asyncio
import json
import os
import sys

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


async def main(skill: str):
    http = httpx2.AsyncClient(headers={"Authorization": f"Bearer {os.environ['MCP_BANK_TOKEN']}"})
    async with http, Client(streamable_http_client(os.environ["MCP_BANK_URL"],
                                                   http_client=http)) as client:
        print("tools:", [t.name for t in (await client.list_tools()).tools])
        found = await client.call_tool("search_items", {"skill": skill})
        print("search_items:", json.dumps(found.structured_content)[:300])
        proposal = {"item_id": "demo-external-01", "skill": "reading", "question_type": "mixed_reading",
                    "topic": "External demo", "target_band": [5, 6], "source": "self_written",
                    "license": "CC-BY-4.0", "author": "external-client"}
        sent = await client.call_tool("submit_item", {"item": proposal})
        print("submit_item:", "REFUSED" if sent.is_error else "queued", "-", sent.content[0].text[:120])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "speaking"))
