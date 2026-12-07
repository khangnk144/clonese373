"""Unreviewed difficulty tags are drafts, and a trial run over the real bank works with drafts on.

With drafts on (ALLOW_DRAFT_BANK=1) the real bank starts and every same-origin Listening audio URL
served during the attempt resolves through the audio route; with drafts off it refuses to start
with a report that names why each passage/script was left out."""

import re

import pytest
from placement_api_support import build

from agent.placement.bank import BankUnavailable, build_content, load_placement_bank
from agent.placement.service import PlacementService
from agent.placement.storage import PlacementStore
from evals.placement_fixtures import answer_for, fixture_bank
from evals.placement_simulator import rid

ATTEMPT = "0000000a" + "0" * 24
BASE = "/api/placement/attempts"
PENDING = {"status": "pending_human_review", "reviewer": None, "reviewed_at": None}
APPROVED = {"status": "approved", "reviewer": "Member B", "reviewed_at": "2026-11-26"}


def with_reading(field, value):
    """Fixture bank (fully approved) with one review field replaced on every Reading passage;
    value None removes the field."""
    bank = fixture_bank()
    for stim in bank["reading"]:
        stim.pop(field, None)
        if value is not None:
            stim[field] = dict(value)
    return bank


def reading_refused(bank) -> set:
    with pytest.raises(BankUnavailable) as caught:
        build_content(bank, ATTEMPT, allow_drafts=False)
    assert {m["skill"] for m in caught.value.payload["missing"]} == {"reading"}
    return {e["reason"] for e in caught.value.payload["excluded"]}


@pytest.mark.parametrize("review", [
    PENDING, {**APPROVED, "reviewer": None}, {**APPROVED, "reviewed_at": ""},
    {**APPROVED, "status": "Approved"}, {"status": "approved"}, None,
])
def test_difficulty_tags_without_a_recorded_approval_are_drafts(review):
    """Fail closed: only status "approved" with reviewer and reviewed_at counts; a tagged
    passage with no difficulty_review at all is not approved either."""
    reasons = reading_refused(with_reading("difficulty_review", review))
    assert reasons == {"difficulty_pending_review"}


@pytest.mark.parametrize("verification", [
    PENDING, {**APPROVED, "reviewer": None}, {"status": "approved"}, {"status": "draft"}, None,
])
def test_passages_without_a_recorded_verification_are_drafts(verification):
    reasons = reading_refused(with_reading("verification", verification))
    assert reasons == {"pending_human_review"}


def test_unapproved_passages_are_served_when_drafts_are_enabled():
    bank = with_reading("difficulty_review", PENDING)
    bank = {**bank, "reading": [{**s, "verification": dict(PENDING)} for s in bank["reading"]]}
    content = build_content(bank, ATTEMPT, allow_drafts=True)
    assert content["report"]["pool"]["reading"] == {"low": 10, "mid": 15, "high": 10}


def test_fully_approved_passages_are_served_without_drafts():
    content = build_content(with_reading("difficulty_review", APPROVED), ATTEMPT,
                            allow_drafts=False)
    assert content["report"]["excluded"] == 0


def real_service(tmp_path, allow_drafts):
    return PlacementService(PlacementStore(tmp_path / "p.sqlite3"), trace_dir=tmp_path / "t",
                            allow_drafts=allow_drafts)


def test_real_bank_with_drafts_off_refuses_with_a_clear_report(tmp_path, monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "0")
    service = real_service(tmp_path, None)  # the env setting decides
    client, _ = build(tmp_path, service=service)
    try:
        response = client.post(BASE, json={"request_id": rid()})
        body = response.json()
        assert (response.status_code, body["code"]) == (503, "placement_bank_insufficient")
        reasons = {e["reason"] for e in body["excluded"]}
        assert reasons == {"pending_human_review", "difficulty_pending_review"}
        assert {m["skill"] for m in body["missing"] if m["difficulty"]} == {"reading", "listening"}
    finally:
        service.store.close()


def test_real_bank_trial_with_drafts_on_serves_resolvable_audio(tmp_path, monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")
    raw = load_placement_bank()
    keys = {q["question_id"]: q for skill in ("reading", "listening") for s in raw[skill]
            for q in s["questions"]}
    transcripts = [s["transcript"][:50] for s in raw["listening"]]
    service = real_service(tmp_path, None)
    client, _ = build(tmp_path, service=service)
    try:
        response = client.post(BASE, json={"request_id": rid()})
        assert response.status_code == 201, response.text
        view, texts, audio, titles = response.json(), [response.text], set(), set()
        while view["phase"] in ("reading", "listening"):
            item = view["current_item"]
            if item["stimulus"]["kind"] == "audio":
                audio.add(item["stimulus"]["audio_url"])
                titles.add(item["stimulus"]["title"])
            response = client.post(f"{BASE}/{view['attempt_id']}/answer", json={
                "request_id": rid(), "item_id": item["item_id"],
                **answer_for(keys[item["item_id"]], True)})
            assert response.status_code == 200, response.text
            view = response.json()
            texts.append(response.text)
        assert view["phase"] == "writing"
        local = sorted(u for u in audio if u.startswith("/"))
        assert local, audio  # the new scripts are reachable in a normal run
        for url in local:
            served = client.get(url)
            assert served.status_code == 200 and served.headers["content-type"] == "audio/mpeg"
        joined = "".join(texts)
        assert titles and not [t for t in titles if re.match(r"\s*(section|part)\s*\d", t, re.I)]
        assert '"transcript"' not in joined and not [t for t in transcripts if t in joined]
    finally:
        service.store.close()
