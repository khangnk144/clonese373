"""UC-11 at the MCP protocol level: a real ielts-bank server over stdio, driven by a real client."""

import hashlib
import json

import pytest

from agent.bank import bank_get_item
from agent.config import ROOT
from evals.mcp_fixtures import (
    GOOD_ITEM,
    LEARNER,
    LISTENING_ITEM,
    OTHER,
    READING_ITEM,
    audit_rows,
    call,
    exam_untouched,
    exam_with_listening_submitted,
    run,
    stdio_client,
    trace_events,
)

HIDDEN_FIELDS = ("answer_key", "accepted_answers", "evidence_span", "transcript")


def bank_digest():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT / "data" / "bank").glob("*.json")}


def field_names(value):
    if isinstance(value, dict):
        return set(value) | {n for v in value.values() for n in field_names(v)}
    if isinstance(value, list):
        return {n for v in value for n in field_names(v)}
    return set()


def answer_texts():
    """Explanations and listening transcripts exist only in the answer data (a multiple-choice key
    appears among its options and evidence spans quote the passage, so those are checked by field
    name instead). None of these texts may be served."""
    texts = set()
    for skill in ("reading", "listening"):
        for item in json.loads((ROOT / "data/bank" / f"{skill}.json").read_text("utf-8")):
            for q in item["questions"]:
                texts.add(q.get("explanation") or "")
            texts.add(item.get("transcript", "")[:80])
    return {t for t in texts if len(t) > 25}


def test_every_tool_and_resource_works_for_a_valid_call(tmp_path):
    attempt = exam_with_listening_submitted(tmp_path)

    async def scenario():
        async with stdio_client(tmp_path, "learner") as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert set(tools) == {"search_items", "get_item", "get_answer_key"}
            found = (await call(client, "search_items", skill="reading", target_band=6))[1]
            assert found["count"] > 0 and {"item_id", "license", "target_band"} <= set(found["items"][0])
            item = (await call(client, "get_item", item_id=READING_ITEM))[1]
            assert item["item_id"] == READING_ITEM and item["questions"]
            key = (await call(client, "get_answer_key", item_id=LISTENING_ITEM,
                              attempt_id=attempt))[1]
            assert key["answers"] and all(a["answer_key"] for a in key["answers"])
            topics = json.loads((await client.read_resource("ielts-bank://topics")).contents[0].text)
            stats = json.loads((await client.read_resource("ielts-bank://stats")).contents[0].text)
            licence = json.loads((await client.read_resource(
                f"ielts-bank://licenses/{READING_ITEM}")).contents[0].text)
            assert set(topics) == {"reading", "listening", "writing", "speaking"}
            assert stats["total"] == sum(stats["by_skill"].values())
            assert licence["item_id"] == READING_ITEM and licence["license"]
        async with stdio_client(tmp_path, "teacher") as client:
            assert "submit_item" in {t.name for t in (await client.list_tools()).tools}
            sent = (await call(client, "submit_item", item=GOOD_ITEM))[1]
            assert sent == {"status": "pending_human_review", "item_id": GOOD_ITEM["item_id"]}

    run(scenario())


@pytest.mark.parametrize("case", ["not_submitted", "other_learner", "unknown", "no_owner",
                                  "item_not_in_attempt", "no_key_skill", "no_learner"])
def test_answer_key_is_refused_unless_the_same_learner_submitted(tmp_path, case):
    submitted = exam_with_listening_submitted(tmp_path)
    attempt, item, learner = submitted, LISTENING_ITEM, LEARNER
    if case == "not_submitted":
        attempt, item = submitted, READING_ITEM  # Reading of the same exam is still open
    elif case == "other_learner":
        learner = OTHER
    elif case == "unknown":
        attempt = "does-not-exist"
    elif case == "no_owner":  # AUTH_REQUIRED=0 deployments never register owners
        attempt = exam_untouched(tmp_path, owner=OTHER)
        learner = None
    elif case == "item_not_in_attempt":
        item = "ls-sports-centre"  # a Listening item that belongs to paper 3
    elif case == "no_key_skill":
        item = "sp-riverside"
    elif case == "no_learner":
        learner = None

    async def scenario():
        async with stdio_client(tmp_path, "learner", learner) as client:
            error, text = await call(client, "get_answer_key", item_id=item, attempt_id=attempt)
            assert error and "refused" in text
            assert "answers" not in text

    run(scenario())
    last = audit_rows(tmp_path)[-1]
    assert last["action"] == "mcp_call" and last["outcome"] == "denied"
    assert "refused" not in (last["reason"] or "")


def test_other_learners_attempt_is_indistinguishable_from_an_unknown_one(tmp_path):
    attempt = exam_with_listening_submitted(tmp_path, owner=OTHER)

    async def scenario():
        async with stdio_client(tmp_path, "learner") as client:
            theirs = await call(client, "get_answer_key", item_id=LISTENING_ITEM, attempt_id=attempt)
            unknown = await call(client, "get_answer_key", item_id=LISTENING_ITEM, attempt_id="nope")
            assert theirs == unknown

    run(scenario())
    reasons = [r["reason"] for r in audit_rows(tmp_path) if r["resource_id"] == "get_answer_key"]
    assert reasons == ["attempt_not_owned", "attempt_unknown"]  # the audit keeps the real cause


def test_learner_and_agent_cannot_submit_items(tmp_path):
    before = bank_digest()

    async def scenario(scope):
        async with stdio_client(tmp_path, scope) as client:
            assert "submit_item" not in {t.name for t in (await client.list_tools()).tools}
            error, text = await call(client, "submit_item", item=GOOD_ITEM)  # called anyway
            assert error and "scope_not_allowed" in text

    run(scenario("learner"))
    run(scenario("agent"))
    assert not (tmp_path / "mcp" / "pending-items.jsonl").exists()
    assert bank_digest() == before
    denied = [r for r in audit_rows(tmp_path) if r["resource_id"] == "submit_item"]
    assert [r["outcome"] for r in denied] == ["denied", "denied"]


@pytest.mark.parametrize("change,reason", [
    ({"license": None}, "missing_license"),
    ({"source": None}, "missing_source"),
    ({"license": "All-Rights-Reserved"}, "license_not_allowed"),
    ({"license": "Public-Domain"}, "license_not_allowed"),
    ({"source": "scraped"}, "source_not_allowed"),
    ({"source": "llm_generated", "verification": {"status": "approved"}},
     "llm_draft_must_stay_pending"),
    ({"source": "llm_generated_verified"}, "verified_source_needs_recorded_approval"),
    ({"item_id": READING_ITEM}, "duplicate_item_id"),
    ({"target_band": [7, 5]}, "invalid_target_band"),
])
def test_submit_item_refuses_bad_provenance(tmp_path, change, reason):
    item = {k: v for k, v in {**GOOD_ITEM, **change}.items() if v is not None}

    async def scenario():
        async with stdio_client(tmp_path, "teacher") as client:
            error, text = await call(client, "submit_item", item=item)
            assert error and reason in text

    run(scenario())
    assert not (tmp_path / "mcp" / "pending-items.jsonl").exists()
    assert audit_rows(tmp_path)[-1]["reason"] == reason


def test_accepted_submission_is_queued_not_banked_and_not_served(tmp_path):
    before = bank_digest()

    async def scenario():
        async with stdio_client(tmp_path, "teacher") as client:
            assert not (await call(client, "submit_item", item=GOOD_ITEM))[0]
            again = await call(client, "submit_item", item=GOOD_ITEM)
            assert again[0] and "duplicate_item_id" in again[1]
            assert (await call(client, "get_item", item_id=GOOD_ITEM["item_id"]))[0]
            assert (await call(client, "search_items", topic="beekeeping"))[1]["count"] == 0

    run(scenario())
    queued = [json.loads(x) for x in (tmp_path / "mcp/pending-items.jsonl").read_text("utf-8").splitlines()]
    assert len(queued) == 1 and queued[0]["status"] == "pending_human_review"
    assert queued[0]["item"]["item_id"] == GOOD_ITEM["item_id"]
    assert bank_digest() == before


def test_no_answer_key_text_in_search_or_get_item(tmp_path):
    leaks = answer_texts()
    assert leaks

    async def scenario(scope):
        async with stdio_client(tmp_path, scope) as client:
            served = [(await call(client, "search_items"))[1]]
            for skill in ("reading", "listening", "writing"):
                for summary in (await call(client, "search_items", skill=skill))[1]["items"]:
                    served.append((await call(client, "get_item", item_id=summary["item_id"]))[1])
            assert len(served) > 50
            assert not field_names(served) & set(HIDDEN_FIELDS)
            blob = json.dumps(served)
            assert not [text for text in leaks if text in blob]

    run(scenario("learner"))
    run(scenario("agent"))


def test_speaking_part3_is_hidden_from_learners_and_whole_for_the_agent(tmp_path):
    async def scenario(scope):
        async with stdio_client(tmp_path, scope) as client:
            return (await call(client, "get_item", item_id="sp-riverside"))[1]

    learner, agent = run(scenario("learner")), run(scenario("agent"))
    assert "part3_question_pool" not in learner and learner["part1"] == agent["part1"]
    assert agent == bank_get_item("sp-riverside")  # same item, same bank version hash


def test_every_call_is_in_the_audit_log_and_the_trace(tmp_path):
    attempt = exam_with_listening_submitted(tmp_path)

    async def scenario():
        async with stdio_client(tmp_path, "learner") as client:
            await call(client, "search_items", skill="speaking", topic="private words")
            await call(client, "get_item", item_id=READING_ITEM)
            await call(client, "get_answer_key", item_id=READING_ITEM, attempt_id=attempt)
            await call(client, "get_answer_key", item_id=LISTENING_ITEM, attempt_id=attempt)
            await call(client, "submit_item", item=GOOD_ITEM)
            await call(client, "search_items", skill="not-a-skill")  # fails argument validation
            await client.read_resource("ielts-bank://stats")

    run(scenario())
    calls = [(r["resource_id"], r["outcome"]) for r in audit_rows(tmp_path)
             if r["resource_id"] != "list_tools"]
    assert calls == [("search_items", "allowed"), ("get_item", "allowed"),
                     ("get_answer_key", "denied"), ("get_answer_key", "allowed"),
                     ("submit_item", "denied"), ("search_items", "error"),
                     ("ielts-bank://stats", "allowed")]
    rows = [r for r in audit_rows(tmp_path) if r["resource_id"] != "list_tools"]
    assert {r["actor_id"] for r in rows} == {LEARNER} and {r["actor_role"] for r in rows} == {"learner"}
    text = json.dumps(rows)
    assert "private words" not in text and attempt not in text  # free text and attempt id stay out
    events = [e for e in trace_events(tmp_path) if e["event"] in ("tool_completed", "resource_read")
              and e["tool"] != "list_tools"]
    assert [(e["tool"], e["outcome"]) for e in events] == calls
    assert all(e["scope"] == "learner" and e["duration_ms"] >= 0 for e in events)
