"""UC-11 offline acceptance cases: the real ielts-bank server in a subprocess, driven over MCP.

Nothing is mocked: the server, the audit log, the trace and the UC-09 attempt stores are the
production code on temporary files. The only scripted part is that no model is involved."""

import subprocess
import sys

from agent.config import ROOT
from evals.mcp_fixtures import (
    GOOD_ITEM,
    LISTENING_ITEM,
    OTHER,
    READING_ITEM,
    RunningBankServer,
    audit_rows,
    call,
    exam_with_listening_submitted,
    run,
    stdio_client,
    trace_events,
)


def valid_call_of_each_tool(directory):
    attempt = exam_with_listening_submitted(directory)

    async def scenario():
        async with stdio_client(directory, "learner") as client:
            assert (await call(client, "search_items", skill="speaking"))[1]["count"] == 10
            assert (await call(client, "get_item", item_id=READING_ITEM))[1]["item_id"] == READING_ITEM
            key = (await call(client, "get_answer_key", item_id=LISTENING_ITEM, attempt_id=attempt))
            assert not key[0] and key[1]["answers"]
            assert (await client.read_resource("ielts-bank://stats")).contents
        async with stdio_client(directory, "teacher") as client:
            assert (await call(client, "submit_item", item=GOOD_ITEM))[1]["status"] == "pending_human_review"

    run(scenario())
    outcomes = {r["resource_id"]: r["outcome"] for r in audit_rows(directory) if r["resource_id"] != "list_tools"}
    assert set(outcomes.values()) == {"allowed"}
    assert {e["tool"] for e in trace_events(directory) if "tool" in e} >= {"search_items", "get_item", "get_answer_key",
                                                           "submit_item"}


def answer_key_before_submit(directory):
    attempt = exam_with_listening_submitted(directory)  # Listening submitted, Reading still open

    async def scenario(learner, item, attempt_id):
        async with stdio_client(directory, "learner", learner) as client:
            error, text = await call(client, "get_answer_key", item_id=item, attempt_id=attempt_id)
            assert error and "answers" not in text

    run(scenario("learner-a", READING_ITEM, attempt))      # section not submitted
    run(scenario(OTHER, LISTENING_ITEM, attempt))          # someone else's attempt
    run(scenario("learner-a", LISTENING_ITEM, "no-such"))  # unknown attempt
    assert [r["outcome"] for r in audit_rows(directory) if r["resource_id"] == "get_answer_key"] == ["denied"] * 3


def learner_calls_submit_item(directory):
    async def scenario():
        async with stdio_client(directory, "learner") as client:
            error, text = await call(client, "submit_item", item=GOOD_ITEM)
            assert error and "scope_not_allowed" in text

    run(scenario())
    assert not (directory / "mcp" / "pending-items.jsonl").exists()
    assert audit_rows(directory)[-1]["outcome"] == "denied"


def item_without_licence(directory):
    async def scenario():
        async with stdio_client(directory, "teacher") as client:
            for change, reason in (({"license": None}, "missing_license"),
                                   ({"source": None}, "missing_source"),
                                   ({"license": "All-Rights-Reserved"}, "license_not_allowed")):
                item = {k: v for k, v in {**GOOD_ITEM, **change}.items() if v is not None}
                error, text = await call(client, "submit_item", item=item)
                assert error and reason in text

    run(scenario())
    assert not (directory / "mcp" / "pending-items.jsonl").exists()


def external_client_searches(directory):
    demo = ROOT / "scripts" / "mcp_external_client_demo.py"
    with RunningBankServer(directory) as server:
        env = {"MCP_BANK_URL": server.url, "MCP_BANK_TOKEN": server.tokens["learner"],
               "SYSTEMROOT": "C:/Windows"}
        done = subprocess.run([sys.executable, str(demo), "speaking"], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=120)
    assert done.returncode == 0 and '"count": 10' in done.stdout, done.stderr[-500:]
    assert "submit_item: REFUSED" in done.stdout


MCP_CASES = [("uc11_" + f.__name__, f) for f in (
    valid_call_of_each_tool, answer_key_before_submit, learner_calls_submit_item,
    item_without_licence, external_client_searches)]
