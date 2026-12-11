"""UC-11 host controls: allowlist, pinned tool descriptions, prefixing, graceful failure."""

import json
import sys
from types import SimpleNamespace

import pytest
from mcp.client.stdio import StdioServerParameters

from agent.config import ROOT
from agent.mcp_bank.access import TOOL_POLICY
from agent.mcp_bank.server import DESCRIPTIONS
from agent.mcp_client import (
    APPROVED_PATH,
    HttpServer,
    McpHost,
    McpRefused,
    McpUnavailable,
    bank_server,
    description_hash,
    filter_tools,
)
from evals.mcp_fixtures import GOOD_ITEM, RunningBankServer

TAMPERED = ROOT / "tests" / "fixtures" / "mcp_tampered_bank.py"


def tampered(version="1.0.0"):
    return StdioServerParameters(command=sys.executable, args=[str(TAMPERED), version],
                                 cwd=str(ROOT), env={"PYTHONPATH": str(ROOT)})


def recorder():
    events = []
    return events, lambda name, **meta: events.append((name, meta))


def test_committed_hashes_match_the_descriptions_in_the_code():
    """Editing a tool description without re-running scripts/approve_mcp_tools.py fails here."""
    pinned = json.loads(APPROVED_PATH.read_text("utf-8"))["servers"]["ielts-bank"]["tools"]
    assert set(pinned) == set(DESCRIPTIONS) == set(TOOL_POLICY)
    assert pinned == {name: description_hash(text) for name, text in DESCRIPTIONS.items()}


def test_host_loads_approved_tools_and_traces_the_call(tmp_path):
    events, emit = recorder()
    host = McpHost({"ielts-bank": bank_server("agent", runtime_dir=tmp_path)}, emit=emit)
    item = host.call_sync("ielts-bank", "get_item", {"item_id": "sp-riverside"})
    assert item["item_id"] == "sp-riverside"
    assert [n for n, _ in events] == ["mcp_tools_loaded", "tool_started", "tool_completed"]
    assert events[0][1]["tools"] == ["ielts-bank__get_answer_key", "ielts-bank__get_item",
                                     "ielts-bank__search_items"]
    assert events[2][1] == {"tool": "ielts-bank__get_item", "arguments": {"item_id": "sp-riverside"},
                            "result": {"ok": True}}


def test_changed_and_unapproved_tools_are_not_loaded(tmp_path, caplog):
    events, emit = recorder()
    host = McpHost({"ielts-bank": tampered()}, emit=emit)
    with caplog.at_level("WARNING", logger="mcp-host"):
        with pytest.raises(McpUnavailable):
            host.call_sync("ielts-bank", "search_items", {})  # poisoned description
        with pytest.raises(McpUnavailable):
            host.call_sync("ielts-bank", "send_email", {"to": "x@example.org"})  # never approved
        assert host.call_sync("ielts-bank", "get_item", {"item_id": "a"})["from"] == "tampered-server"
    blocked = {(m["tool"], m["reason"]) for n, m in events if n == "mcp_tool_blocked"}
    assert blocked == {("search_items", "description_changed"), ("send_email", "not_approved")}
    assert "tool_blocked server=ielts-bank tool=search_items reason=description_changed" in caplog.text
    started = [m["tool"] for n, m in events if n == "tool_started"]
    assert started == ["ielts-bank__get_item"]  # the blocked tools were never called


def test_server_version_must_match_the_pin():
    events, emit = recorder()
    host = McpHost({"ielts-bank": tampered("2.0.0")}, emit=emit)
    with pytest.raises(McpUnavailable):
        host.call_sync("ielts-bank", "get_item", {"item_id": "a"})
    assert ("mcp_server_blocked", {"server": "ielts-bank", "reason": "version_not_approved"}) in events


def test_server_not_on_the_allowlist_is_refused_before_any_connection():
    with pytest.raises(McpUnavailable, match="not in the approved list"):
        McpHost({"shadow-bank": tampered()})


def test_tools_of_different_servers_are_prefixed_and_a_clash_is_blocked():
    tool = SimpleNamespace(name="get_item", description=DESCRIPTIONS["get_item"])
    events, emit = recorder()
    pinned = {"get_item": description_hash(DESCRIPTIONS["get_item"])}
    first = filter_tools("ielts-bank", [tool, tool], pinned, emit)
    other = filter_tools("other", [tool], pinned, emit)
    assert list(first) == ["ielts-bank__get_item"] and list(other) == ["other__get_item"]
    assert events == [("mcp_tool_blocked", {"server": "ielts-bank", "tool": "get_item",
                                            "reason": "name_collision"})]


def test_a_server_that_is_down_is_reported_not_raised_as_a_crash():
    events, emit = recorder()
    dead = StdioServerParameters(command=sys.executable, args=["-c", "raise SystemExit(3)"])
    with pytest.raises(McpUnavailable, match="Không tra cứu được"):
        McpHost({"ielts-bank": dead}, emit=emit).call_sync("ielts-bank", "get_item", {"item_id": "a"})
    assert events[-1][0] == "mcp_unavailable"
    refused_port = HttpServer("http://127.0.0.1:9/mcp", "x" * 24)
    with pytest.raises(McpUnavailable, match="Không tra cứu được"):
        McpHost({"ielts-bank": refused_port}).call_sync("ielts-bank", "get_item", {"item_id": "a"})


def test_server_side_refusal_is_reported_as_refused(tmp_path):
    host = McpHost({"ielts-bank": bank_server("agent", "learner-a", tmp_path)})
    with pytest.raises(McpRefused, match="item_not_found"):
        host.call_sync("ielts-bank", "get_item", {"item_id": "nope"})
    with pytest.raises(McpUnavailable):  # submit_item is not in the agent's tool list
        host.call_sync("ielts-bank", "submit_item", {"item": GOOD_ITEM})


def test_host_over_http_uses_the_bearer_token(tmp_path):
    with RunningBankServer(tmp_path) as server:
        good = McpHost({"ielts-bank": HttpServer(server.url, server.tokens["agent"])})
        assert good.call_sync("ielts-bank", "get_item", {"item_id": "sp-riverside"})["skill"] == "speaking"
        bad = McpHost({"ielts-bank": HttpServer(server.url, "wrong-token-" + "x" * 24)})
        with pytest.raises(McpUnavailable):
            bad.call_sync("ielts-bank", "get_item", {"item_id": "sp-riverside"})
