"""UC-11 over streamable HTTP: bearer tokens map to scopes; an external plain client connects."""

import subprocess
import sys

import httpx
import pytest

from agent.config import ROOT
from evals.mcp_fixtures import RunningBankServer, audit_rows

DEMO = ROOT / "scripts" / "mcp_external_client_demo.py"
INITIALIZE = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
    "protocolVersion": "2025-03-26", "capabilities": {},
    "clientInfo": {"name": "raw-test", "version": "0"}}}
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def external_client(server, token, skill="speaking"):
    """The demo script in a separate process: a plain MCP client that knows nothing of the host."""
    env = {"PATH": "", "MCP_BANK_URL": server.url, "MCP_BANK_TOKEN": token}
    return subprocess.run([sys.executable, str(DEMO), skill], cwd=ROOT, env={**env, "SYSTEMROOT": "C:/Windows"},
                          capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("authorization", [None, "Bearer", "Bearer not-a-known-token-" + "x" * 24,
                                           "Basic abc"])
def test_http_without_a_known_token_is_refused(tmp_path, authorization):
    with RunningBankServer(tmp_path) as server:
        headers = dict(HEADERS, **({"Authorization": authorization} if authorization else {}))
        response = httpx.post(server.url, json=INITIALIZE, headers=headers, timeout=20)
        assert response.status_code == 401
    assert audit_rows(tmp_path) == []  # nothing reached the tools


def test_external_client_searches_with_a_learner_token_and_cannot_submit(tmp_path):
    with RunningBankServer(tmp_path) as server:
        done = external_client(server, server.tokens["learner"])
    assert done.returncode == 0, done.stderr[-800:]
    assert "tools: ['search_items', 'get_item', 'get_answer_key']" in done.stdout
    assert '"count": 10' in done.stdout  # the ten Speaking sets
    assert "submit_item: REFUSED" in done.stdout and "scope_not_allowed" in done.stdout
    assert not (tmp_path / "mcp" / "pending-items.jsonl").exists()
    submit = [r for r in audit_rows(tmp_path) if r["resource_id"] == "submit_item"]
    assert [(r["actor_role"], r["outcome"], r["reason"]) for r in submit] == [
        ("learner", "denied", "scope_not_allowed")]


def test_external_client_with_a_teacher_token_can_queue_a_proposal(tmp_path):
    with RunningBankServer(tmp_path) as server:
        done = external_client(server, server.tokens["teacher"], skill="reading")
    assert done.returncode == 0, done.stderr[-800:]
    assert "'submit_item'" in done.stdout and "submit_item: queued" in done.stdout
    assert (tmp_path / "mcp" / "pending-items.jsonl").exists()
    roles = {r["actor_role"] for r in audit_rows(tmp_path)}
    assert roles == {"teacher"}
