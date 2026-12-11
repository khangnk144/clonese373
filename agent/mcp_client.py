"""UC-11 host side: the controls that sit outside the model when the agent uses an MCP server.

* Allowlist: only servers named in data/mcp/approved_tools.json are contacted, at the pinned
  server version.
* Tool pinning: only tools whose description SHA-256 matches the approved file are loaded. A new or
  changed description (tool poisoning, rug pull) is blocked, logged and traced.
* Prefix: tools are exposed to callers as `<server>__<tool>`; a clash blocks the later tool.
* Failure: a server that is down, slow or refuses is reported as McpUnavailable / McpRefused (both
  ValueError, so the web layer answers 400 with a readable message) instead of crashing."""

import asyncio
import hashlib
import json
import logging
import os
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import httpx2
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.client.streamable_http import streamable_http_client

from agent.bank import drafts_enabled, validate_bank
from agent.config import ROOT

log = logging.getLogger("mcp-host")
APPROVED_PATH = ROOT / "data" / "mcp" / "approved_tools.json"
TIMEOUT_SECONDS = 30
UNAVAILABLE = "Không tra cứu được ngân hàng đề qua MCP lúc này."
Emit = Callable[..., None]


class McpUnavailable(ValueError):
    """The server cannot be used: down, slow, not approved, or the tool was blocked."""


class McpRefused(ValueError):
    """The server answered, and refused the call (scope, ownership, unknown item)."""


@dataclass(frozen=True)
class HttpServer:
    url: str
    token: str


def description_hash(description: str | None) -> str:
    return hashlib.sha256((description or "").encode("utf-8")).hexdigest()


def load_approved(path: Path | None = None) -> dict:
    return json.loads(Path(path or APPROVED_PATH).read_text(encoding="utf-8"))["servers"]


def exposed_name(server: str, tool: str) -> str:
    return f"{server}__{tool}"


def filter_tools(server: str, tools: list, approved_tools: dict, emit: Emit) -> dict:
    """{exposed name: tool} for the tools whose description hash is approved. Everything else is
    blocked with a warning and a trace event."""
    loaded: dict = {}
    for tool in tools:
        reason = None
        if tool.name not in approved_tools:
            reason = "not_approved"
        elif approved_tools[tool.name] != description_hash(tool.description):
            reason = "description_changed"
        elif exposed_name(server, tool.name) in loaded:
            reason = "name_collision"
        if reason:
            log.warning("tool_blocked server=%s tool=%s reason=%s", server, tool.name, reason)
            emit("mcp_tool_blocked", server=server, tool=tool.name, reason=reason)
        else:
            loaded[exposed_name(server, tool.name)] = tool
    return loaded


def bank_server(scope: str = "agent", learner_id: str | None = None,
                runtime_dir: Path | str | None = None) -> StdioServerParameters:
    """Launch parameters for ielts-bank over stdio: the host, not the model, fixes the scope."""
    args = ["-m", "agent.mcp_bank", "--scope", scope]
    if learner_id:
        args += ["--learner-id", learner_id]
    if runtime_dir := runtime_dir or os.getenv("MCP_BANK_RUNTIME_DIR"):
        args += ["--runtime-dir", str(runtime_dir)]
    return StdioServerParameters(command=sys.executable, args=args, cwd=str(ROOT))


class McpHost:
    def __init__(self, servers: dict, approved_path: Path | None = None, emit: Emit | None = None):
        self.approved = load_approved(approved_path)
        for name in servers:
            if name not in self.approved:
                raise McpUnavailable(f"MCP server '{name}' is not in the approved list.")
        self.servers = servers
        self.emit = emit or (lambda name, **meta: None)

    def _client(self, server: str):
        target = self.servers[server]
        if isinstance(target, HttpServer):
            http = httpx2.AsyncClient(headers={"Authorization": f"Bearer {target.token}"})
            return Client(streamable_http_client(target.url, http_client=http),
                          read_timeout_seconds=TIMEOUT_SECONDS), http
        return Client(target, read_timeout_seconds=TIMEOUT_SECONDS), None

    async def _call(self, server: str, tool: str, arguments: dict):
        client, http = self._client(server)
        try:
            async with client:
                pinned = self.approved[server]
                if client.server_info.version != pinned["server_version"]:
                    self.emit("mcp_server_blocked", server=server, reason="version_not_approved")
                    raise McpUnavailable(UNAVAILABLE)
                loaded = filter_tools(server, (await client.list_tools()).tools, pinned["tools"],
                                      self.emit)
                self.emit("mcp_tools_loaded", server=server, tools=sorted(loaded))
                name = exposed_name(server, tool)
                if name not in loaded:
                    raise McpUnavailable(UNAVAILABLE)
                self.emit("tool_started", tool=name, arguments=arguments)
                result = await client.call_tool(tool, arguments)
        finally:
            if http:
                await http.aclose()
        ok = not result.is_error
        self.emit("tool_completed", tool=name, arguments=arguments, result={"ok": ok})
        if not ok:
            raise McpRefused(result.content[0].text if result.content else "refused")
        return result.structured_content

    async def call(self, server: str, tool: str, arguments: dict):
        try:
            return await asyncio.wait_for(self._call(server, tool, arguments), TIMEOUT_SECONDS * 2)
        except (McpUnavailable, McpRefused):
            raise
        except Exception as error:  # noqa: BLE001 - server down, bad launch, protocol or timeout
            log.warning("mcp_unavailable server=%s error=%s", server, type(error).__name__)
            self.emit("mcp_unavailable", server=server, error_type=type(error).__name__)
            raise McpUnavailable(UNAVAILABLE) from error

    def call_sync(self, server: str, tool: str, arguments: dict):
        """Blocking wrapper; runs on its own thread when called from inside an event loop."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.call(server, tool, arguments))
        with ThreadPoolExecutor(1) as pool:
            return pool.submit(asyncio.run, self.call(server, tool, arguments)).result()


def fetch_bank_item(item_id: str, emit: Emit | None = None, host: McpHost | None = None) -> dict:
    """The Speaking item through ielts-bank (agent scope), checked with the same bank rules as the
    file path before it is used."""
    host = host or McpHost({"ielts-bank": bank_server()}, emit=emit)
    try:
        item = host.call_sync("ielts-bank", "get_item", {"item_id": item_id})
    except McpRefused as refusal:
        if "item_not_found" in str(refusal):
            raise ValueError("Unknown speaking item.") from None
        raise
    validate_bank([item], allow_drafts=drafts_enabled())
    return item
