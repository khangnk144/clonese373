"""UC-03 Speaking fetches its item through the ielts-bank MCP server when BANK_VIA_MCP=1."""

import json
import sys

import pytest
from mcp.client.stdio import StdioServerParameters

import agent.mcp_client as mcp_client
from agent.bank import bank_get_item, bank_version
from evals.fixtures import complete_session, make_service
from evals.mcp_fixtures import audit_rows


def trace_rows(directory):
    return [json.loads(line) for p in (directory / "traces").glob("*.jsonl")
            for line in p.read_text(encoding="utf-8").splitlines()]


def test_flag_off_by_default_never_touches_mcp(tmp_path, monkeypatch):
    monkeypatch.delenv("BANK_VIA_MCP", raising=False)
    monkeypatch.setattr(mcp_client, "fetch_bank_item", lambda *a, **k: pytest.fail("MCP used"))
    service, _ = make_service(tmp_path)
    assert service.start("sp-riverside").bank_item == bank_get_item("sp-riverside")


def test_full_session_with_the_item_served_over_mcp(tmp_path, monkeypatch):
    monkeypatch.setenv("BANK_VIA_MCP", "1")
    monkeypatch.setenv("MCP_BANK_RUNTIME_DIR", str(tmp_path / "mcp-runtime"))
    service, now = make_service(tmp_path)
    session = complete_session(service, now)
    assert session.part == "completed"
    assert session.bank_item == bank_get_item("sp-riverside")
    assert session.bank_version == bank_version(bank_get_item("sp-riverside"))
    start = next(e["run_id"] for e in trace_rows(tmp_path) if e["event"] == "mcp_tools_loaded")
    events = [(e["event"], e.get("tool")) for e in trace_rows(tmp_path) if e["run_id"] == start]
    assert events[:5] == [
        ("run_started", None), ("mcp_tools_loaded", None), ("tool_started", "ielts-bank__get_item"),
        ("tool_completed", "ielts-bank__get_item"), ("tool_completed", "bank_get_item")]
    rows = [r for r in audit_rows(tmp_path / "mcp-runtime") if r["resource_id"] == "get_item"]
    assert [(r["actor_role"], r["outcome"]) for r in rows] == [("agent", "allowed")]


def test_unknown_item_keeps_the_existing_error(tmp_path, monkeypatch):
    monkeypatch.setenv("BANK_VIA_MCP", "1")
    monkeypatch.setenv("MCP_BANK_RUNTIME_DIR", str(tmp_path / "mcp-runtime"))
    service, _ = make_service(tmp_path)
    with pytest.raises(ValueError, match="Unknown speaking item"):
        service.start("sp-does-not-exist")


def test_server_down_fails_cleanly_and_saves_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("BANK_VIA_MCP", "1")
    dead = StdioServerParameters(command=sys.executable, args=["-c", "raise SystemExit(2)"])
    monkeypatch.setattr(mcp_client, "bank_server", lambda *a, **k: dead)
    service, _ = make_service(tmp_path)
    with pytest.raises(ValueError, match="Không tra cứu được"):
        service.start("sp-riverside")  # no silent fallback to reading the file
    assert service.store.list_sessions() == []
