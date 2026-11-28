"""Placement bank: difficulty resolution, fail-closed validation, eligibility, structured report."""

import copy
import json

import pytest

from agent.placement.bank import BankUnavailable, build_content, load_placement_bank
from evals.placement_fixtures import fixture_bank, untagged_fixture_bank

ATTEMPT = "0000000a" + "0" * 24


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def refused(bank, allow_drafts=True) -> BankUnavailable:
    with pytest.raises(BankUnavailable) as caught:
        build_content(bank, ATTEMPT, allow_drafts=allow_drafts)
    return caught.value


def test_fixture_bank_builds_a_full_snapshot_without_untagged_items():
    content = build_content(fixture_bank(), ATTEMPT, allow_drafts=True)
    assert content["report"]["pool"] == {s: {"low": 10, "mid": 15, "high": 10}
                                         for s in ("reading", "listening")}
    assert content["writing"]["item_id"] == "fx-wt2-1"  # task1 items are never picked
    assert len(content["speaking"]["questions"]) == 5
    assert all(i["answer_key"] for items in content["pool"].values() for i in items)


def test_question_difficulty_overrides_the_passage_and_untagged_is_never_served():
    bank = fixture_bank()
    stim = next(s for s in bank["reading"] if "difficulty" in s)  # passage-level tag
    stim["questions"][0]["difficulty"] = "high"
    stim["questions"][1]["difficulty"] = None
    del bank["reading"][0]["questions"][0]["difficulty"]  # question-level block: now untagged
    content = build_content(bank, ATTEMPT, allow_drafts=True)
    by_id = {i["item_id"]: i for i in content["pool"]["reading"]}
    assert by_id[stim["questions"][0]["question_id"]]["difficulty"] == "high"
    assert by_id[stim["questions"][1]["question_id"]]["difficulty"] == stim["difficulty"]
    assert bank["reading"][0]["questions"][0]["question_id"] not in by_id
    assert content["report"]["untagged"]["reading"] == 1


@pytest.mark.parametrize("change,reason", [
    (lambda q: q.update(difficulty="medium"), "difficulty must be low|mid|high"),
    (lambda q: q.update(answer_key="Z. not an option"), "answer_key must be one of the options"),
    (lambda q: q.update(answer_key=""), "tagged item needs an answer_key"),
])
def test_bad_values_fail_closed(change, reason):
    bank = fixture_bank()
    question = bank["reading"][0]["questions"][0]
    change(question)
    error = refused(bank)
    assert error.code == "placement_bank_invalid"
    assert error.payload["invalid"] == [{"item_id": question["question_id"], "reason": reason}]


def test_ineligible_stimuli_are_excluded_with_a_reason():
    bank = fixture_bank()
    bank["reading"][0]["license"] = ""
    bank["listening"][0].pop("audio_url")
    bank["listening"][1]["verification"]["status"] = "pending_human_review"
    bank["reading"][1]["questions"][0]["question_type"] = "matching_headings"
    error = refused(bank, allow_drafts=False)
    reasons = {(e["stimulus_id"], e["reason"]) for e in error.payload["excluded"]}
    assert {(bank["reading"][0]["item_id"], "missing_license"),
            (bank["listening"][0]["item_id"], "missing_audio_url"),
            (bank["listening"][1]["item_id"], "pending_human_review"),
            (bank["reading"][1]["item_id"], "unsupported_question_type")} <= reasons
    assert error.code == "placement_bank_insufficient"  # 25 eligible listening items remain


def test_untagged_bank_reports_every_gap():
    error = refused(untagged_fixture_bank())
    assert error.code == "placement_bank_insufficient"
    payload = error.payload
    assert payload["requirements"] == {"cluster_size": 5,
                                       "min_items_per_level": {"low": 5, "mid": 10, "high": 5}}
    assert {(m["skill"], m["difficulty"]) for m in payload["missing"]} == {
        (s, lv) for s in ("reading", "listening") for lv in ("low", "mid", "high")}
    assert payload["untagged"] == {"reading": 35, "listening": 35} and payload["detail"]


def test_missing_writing_or_speaking_is_reported():
    bank = fixture_bank()
    bank["writing"] = [w for w in bank["writing"] if w["task_type"] == "task1"]
    bank["speaking"] = []
    missing = refused(bank).payload["missing"]
    assert {"skill": "writing", "difficulty": None, "required": 1, "available": 0} in missing
    assert {"skill": "speaking", "difficulty": None, "required": 1, "available": 0} in missing


def test_writing_and_speaking_pick_is_fixed_per_attempt():
    bank = fixture_bank()
    bank["writing"].append({**bank["writing"][0], "item_id": "fx-wt2-2"})
    first = build_content(copy.deepcopy(bank), "00000001" + "0" * 24, allow_drafts=True)
    second = build_content(copy.deepcopy(bank), "00000002" + "0" * 24, allow_drafts=True)
    assert {first["writing"]["item_id"], second["writing"]["item_id"]} == {"fx-wt2-1", "fx-wt2-2"}


def test_file_loader_refuses_test_fixtures(tmp_path):
    bank = fixture_bank()
    for skill in ("reading", "listening"):
        (tmp_path / f"{skill}.json").write_text(json.dumps(bank[skill]), encoding="utf-8")
    with pytest.raises(ValueError, match="fixtures"):
        load_placement_bank(tmp_path)


def test_real_bank_parses_and_refuses_to_start_while_untagged():
    raw = load_placement_bank()
    tagged = any(q.get("difficulty") is not None or s.get("difficulty") is not None
                 for skill in ("reading", "listening") for s in raw[skill] for q in s["questions"])
    try:
        build_content(raw, ATTEMPT)
    except BankUnavailable as error:
        assert error.code in ("placement_bank_insufficient", "placement_bank_invalid")
        if not tagged:  # today's bank: every R/L skill x level gap is listed
            assert error.code == "placement_bank_insufficient"
            assert len([m for m in error.payload["missing"] if m["difficulty"]]) == 6
        return
    assert tagged, "an untagged bank must never start a placement test"


def test_draft_items_flag_follows_the_recorded_approvals():
    approved = {"status": "approved", "reviewer": "Cô Hà", "reviewed_at": "2026-11-01"}
    bank = fixture_bank()
    for skill in ("reading", "listening"):
        for stim in bank[skill]:
            stim["verification"], stim["difficulty_review"] = dict(approved), dict(approved)
    assert build_content(bank, ATTEMPT, allow_drafts=True)["draft_items"] is False
    bank["reading"][0]["verification"] = {"status": "pending_human_review"}
    assert build_content(bank, ATTEMPT, allow_drafts=True)["draft_items"] is True
