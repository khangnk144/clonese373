"""The `ielts-bank` MCP server: question-bank tools and resources behind scopes.

Enforcement lives here, not in the model's prompt: every request is checked against TOOL_POLICY,
then written to the audit log and the trace whatever the outcome. The SDK's own `call_tool` and
`read_resource` are wrapped, so calls that fail argument validation or name an unknown tool are
recorded too. Audit values hold ids, filters and statuses only, never learner text."""

import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Literal

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError

from agent.audit import AuditLog
from agent.config import ROOT
from agent.mcp_bank import submissions
from agent.mcp_bank.access import (
    RESOURCE_SCOPES,
    SCOPES,
    TOOL_POLICY,
    EnvTokenVerifier,
    Principal,
    principal_of,
)
from agent.mcp_bank.attempts import MockAttempts
from agent.mcp_bank.catalog import KEYED_SKILLS, Catalog
from agent.trace import Trace

SERVER_NAME = "ielts-bank"
SERVER_VERSION = "1.0.0"
log = logging.getLogger("ielts-bank")
_current: ContextVar[Principal] = ContextVar("ielts_bank_principal")

# Written for the model: what the tool does and what to pass, nothing else. The host pins the
# SHA-256 of each text (data/mcp/approved_tools.json), so any edit needs a re-approval.
DESCRIPTIONS = {
    "search_items": (
        "Search the IELTS question bank. Returns item summaries (item_id, skill, question_type, "
        "topic, target_band range, source, license, review_status), never answers. All filters "
        "are optional: skill, question_type, topic (case-insensitive text), target_band (a band "
        "inside the item's range)."),
    "get_item": (
        "Get one question-bank item by item_id, without its answer key."),
    "get_answer_key": (
        "Get the answer key of one Reading or Listening item. Only works for an attempt_id "
        "that belongs to the connected learner and whose section is already submitted."),
    "submit_item": (
        "Propose a new item for the question bank. The item needs source and license. It is "
        "stored as pending_human_review and is not served until a person approves it."),
}
RESOURCES = {
    "ielts-bank://topics": "Topic catalogue: the topics available per skill.",
    "ielts-bank://stats": "Bank statistics: item counts by skill, source, license and review status.",
}
LICENSE_TEMPLATE = "ielts-bank://licenses/{item_id}"
PUBLIC_REASON = {"attempt_unknown": "attempt_not_found", "attempt_not_owned": "attempt_not_found",
                 "attempt_store_unavailable": "attempt_not_found"}


class Refusal(ToolError, ResourceError):
    """A refusal or a lookup miss. `outcome` is what the audit log records."""

    def __init__(self, reason: str, outcome: str = "denied"):
        super().__init__(f"refused: {PUBLIC_REASON.get(reason, reason)}")
        self.reason, self.outcome = reason, outcome


def _refusal_in(error: BaseException) -> Refusal | None:
    while error is not None:
        if isinstance(error, Refusal):
            return error
        error = error.__cause__
    return None


def _id(value) -> str:
    return value if isinstance(value, str) and submissions.ITEM_ID.fullmatch(value) else "<invalid>"


def _summary(name: str, args: dict) -> dict:
    """The loggable part of the arguments: ids and enumerations. Topic text and item content are
    caller-supplied free text, so they appear only as flags."""
    args = args if isinstance(args, dict) else {}
    if name == "search_items":
        return {"skill": args.get("skill"), "question_type": args.get("question_type"),
                "topic_filter": args.get("topic") is not None,
                "target_band": args.get("target_band")}
    if name == "get_answer_key":
        attempt = str(args.get("attempt_id", ""))
        return {"item_id": _id(args.get("item_id")),
                "attempt": hashlib.sha256(attempt.encode()).hexdigest()[:8]}
    if name == "submit_item":
        item = args.get("item") if isinstance(args.get("item"), dict) else {}
        return {"item_id": _id(item.get("item_id")), "skill": item.get("skill"),
                "has_source": bool(item.get("source")), "has_license": bool(item.get("license"))}
    return {"item_id": _id(args["item_id"])} if "item_id" in args else {}


class BankServer(MCPServer):
    def __init__(self, *, runtime_dir: Path, bank_dir: Path | None, fixed: Principal | None,
                 **options):
        super().__init__(SERVER_NAME, version=SERVER_VERSION, **options)
        self.fixed = fixed
        self.catalog = Catalog(bank_dir)
        self.attempts = MockAttempts(runtime_dir / "auth.sqlite3", runtime_dir / "mock.sqlite3")
        self.pending_path = runtime_dir / "mcp" / "pending-items.jsonl"
        self.audit_log = AuditLog(runtime_dir / "audit.sqlite3")
        self.trace = Trace(runtime_dir / "traces" / "mcp")
        self.trace.emit("run_started", use_case="UC11", server=SERVER_NAME, version=SERVER_VERSION)
        self._register()

    # ---- identity, policy and the audit trail ------------------------------------------
    def principal(self) -> Principal:
        if self.fixed is not None:
            return self.fixed
        access = get_access_token()
        if access is None:
            raise Refusal("unauthenticated")
        return principal_of(access)

    def _record(self, principal, kind, name, summary, outcome, reason, started):
        try:
            self.audit_log.record(
                actor_id=principal.label if principal else None,
                actor_role=principal.scope if principal else None, action="mcp_call",
                target_learner_id=principal.learner_id if principal else None,
                resource_kind=f"mcp_{kind}", resource_id=name[:120], new_value=summary,
                outcome=outcome, reason=reason)
        except Exception:  # noqa: BLE001 - the audit trail must not break a read
            log.exception("audit write failed")
        self.trace.emit("tool_completed" if kind == "tool" else "resource_read", server=SERVER_NAME,
                        tool=name[:120], scope=principal.scope if principal else None,
                        learner_id=principal.learner_id if principal else None,
                        outcome=outcome, reason=reason, arguments=summary,
                        duration_ms=round((time.perf_counter() - started) * 1000))

    async def _guarded(self, kind: str, name: str, summary: dict, allowed_scopes,
                       run: Callable[[], Awaitable]):
        started, principal = time.perf_counter(), None
        outcome, reason = "allowed", None
        try:
            principal = self.principal()
            if principal.scope not in allowed_scopes:
                raise Refusal("scope_not_allowed")
            token = _current.set(principal)
            try:
                return await run()
            finally:
                _current.reset(token)
        except (ToolError, ResourceError) as error:
            refusal = _refusal_in(error)
            outcome, reason = (refusal.outcome, refusal.reason) if refusal else ("error", "invalid_request")
            raise
        except Exception:
            outcome, reason = "error", "internal_error"
            raise
        finally:
            self._record(principal, kind, name, summary, outcome, reason, started)

    async def call_tool(self, name, arguments, context=None):
        policy = TOOL_POLICY.get(name)

        async def run():
            if policy is None:
                raise Refusal("unknown_tool")
            return await MCPServer.call_tool(self, name, arguments, context)
        return await self._guarded("tool", name, _summary(name, arguments),
                                   policy["scopes"] if policy else SCOPES, run)

    async def read_resource(self, uri, context=None):
        return await self._guarded(
            "resource", str(uri), {}, RESOURCE_SCOPES,
            lambda: MCPServer.read_resource(self, uri, context))

    async def list_resources(self):
        return await self._guarded("resource", "list_resources", {}, RESOURCE_SCOPES,
                                   lambda: MCPServer.list_resources(self))

    async def list_resource_templates(self):
        return await self._guarded("resource", "list_resource_templates", {}, RESOURCE_SCOPES,
                                   lambda: MCPServer.list_resource_templates(self))

    async def list_tools(self):
        async def run():
            scope = _current.get().scope
            return [t for t in await MCPServer.list_tools(self)
                    if scope in TOOL_POLICY[t.name]["scopes"]]
        return await self._guarded("tool", "list_tools", {}, RESOURCE_SCOPES, run)

    # ---- tools and resources ------------------------------------------------------------
    def _register(self):
        catalog = self.catalog

        @self.tool(name="search_items", description=DESCRIPTIONS["search_items"])
        def search_items(
            skill: Literal["reading", "listening", "writing", "speaking"] | None = None,
            question_type: str | None = None, topic: str | None = None,
            target_band: float | None = None,
        ) -> dict[str, Any]:
            items = catalog.search(skill, question_type, topic, target_band)
            return {"count": len(items), "items": items}

        @self.tool(name="get_item", description=DESCRIPTIONS["get_item"])
        def get_item(item_id: str) -> dict[str, Any]:
            item = catalog.get(item_id)
            if item is None:
                raise Refusal("item_not_found", "error")
            return catalog.view(item, _current.get().scope)

        @self.tool(name="get_answer_key", description=DESCRIPTIONS["get_answer_key"])
        def get_answer_key(item_id: str, attempt_id: str) -> dict[str, Any]:
            item = catalog.get(item_id)
            if item is None:
                raise Refusal("item_not_found", "error")
            if item["skill"] not in KEYED_SKILLS:
                raise Refusal("no_answer_key_for_skill")
            reason = self.attempts.refusal(_current.get().learner_id, attempt_id, item["skill"],
                                           item_id)
            if reason:
                raise Refusal(reason)
            return {"item_id": item_id, "answers": catalog.answer_key(item)}

        @self.tool(name="submit_item", description=DESCRIPTIONS["submit_item"])
        def submit_item(item: dict[str, Any]) -> dict[str, Any]:
            known = set(catalog.items) | submissions.pending_ids(self.pending_path)
            if reason := submissions.refusal(item, known):
                raise Refusal(reason)
            submissions.enqueue(self.pending_path, item, _current.get().label)
            return {"status": submissions.PENDING, "item_id": item["item_id"]}

        @self.resource("ielts-bank://topics", description=RESOURCES["ielts-bank://topics"],
                       mime_type="application/json")
        def topics() -> str:
            return json.dumps(catalog.topics(), ensure_ascii=False)

        @self.resource("ielts-bank://stats", description=RESOURCES["ielts-bank://stats"],
                       mime_type="application/json")
        def stats() -> str:
            return json.dumps(catalog.stats(), ensure_ascii=False)

        @self.resource(LICENSE_TEMPLATE, mime_type="application/json",
                       description="Licence metadata of one item: license, source, author, "
                                   "source_url, attribution, review_status.")
        def license_of(item_id: str) -> str:
            info = catalog.license_info(item_id)
            if info is None:
                raise Refusal("item_not_found", "error")
            return json.dumps(info, ensure_ascii=False)


def build_server(*, runtime_dir: Path | None = None, bank_dir: Path | None = None,
                 fixed: Principal | None = None, tokens: dict | None = None,
                 port: int | None = None) -> BankServer:
    """stdio: pass `fixed` (the host chose the scope). HTTP: pass `tokens` and the loopback port."""
    options: dict[str, Any] = {}
    if tokens is not None:
        base = f"http://127.0.0.1:{port}"
        options = {"token_verifier": EnvTokenVerifier(tokens),
                   "auth": AuthSettings(issuer_url=base, resource_server_url=f"{base}/mcp",
                                        validate_token_resource=False)}
    elif fixed is None:
        raise ValueError("Either a fixed principal (stdio) or tokens (HTTP) is required.")
    return BankServer(runtime_dir=Path(runtime_dir or ROOT / "runtime"), bank_dir=bank_dir,
                      fixed=fixed, **options)
