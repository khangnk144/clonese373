"""Review and approve the tool descriptions of the ielts-bank MCP server.

Run from the repository root:
  uv run python scripts/approve_mcp_tools.py           # show descriptions, hashes and the diff
  uv run python scripts/approve_mcp_tools.py --write   # record them in data/mcp/approved_tools.json

Read every description before using --write: the host loads only tools whose SHA-256 is recorded
there, so this step is the human approval. The server is started with the teacher scope so that
all tools are listed."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp import Client  # noqa: E402

from agent.mcp_client import APPROVED_PATH, bank_server, description_hash  # noqa: E402

SERVER = "ielts-bank"


async def current() -> dict:
    async with Client(bank_server("teacher")) as client:
        tools = (await client.list_tools()).tools
        return {"server_version": client.server_info.version,
                "tools": {t.name: description_hash(t.description) for t in tools},
                "descriptions": {t.name: t.description for t in tools}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="record the current hashes")
    options = parser.parse_args()
    found = asyncio.run(current())
    approved = json.loads(APPROVED_PATH.read_text(encoding="utf-8"))["servers"].get(SERVER, {}) \
        if APPROVED_PATH.exists() else {}
    print(f"{SERVER} version {found['server_version']} (approved: {approved.get('server_version')})")
    for name, digest in found["tools"].items():
        status = "same" if approved.get("tools", {}).get(name) == digest else "CHANGED/NEW"
        print(f"\n[{status}] {name}  sha256={digest}\n{found['descriptions'][name]}")
    for name in set(approved.get("tools", {})) - set(found["tools"]):
        print(f"\n[REMOVED] {name}")
    if options.write:
        APPROVED_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "servers": {SERVER: {
            "server_version": found["server_version"], "tools": found["tools"]}}}
        APPROVED_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote {APPROVED_PATH}")


if __name__ == "__main__":
    main()
