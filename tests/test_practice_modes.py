"""Practice modes run against the offline scripted model; they test flow, not grading."""

import pytest

from agent.bank import bank_get_item
from agent.models import Session
from agent.service import cue_question
from evals.fixtures import SYNTHETIC_ANSWERS, complete_session, make_service

ITEM = "sp-riverside"


def test_part1_mode_ends_after_part1_with_assessment(tmp_path):
    service, _ = make_service(tmp_path)
    session = service.start(ITEM, "part1")
    assert (session.mode, session.part) == ("part1", "part1")
    for text in SYNTHETIC_ANSWERS[:4]:
        session = service.answer(session.session_id, text)
    assert session.part == "completed"
    assert [a.part for a in session.answers] == [1, 1, 1, 1]
    assert session.followups == [] and session.assessment["criteria"][-1]["band"] is None


def test_part2_mode_requires_preparation_then_completes(tmp_path):
    service, now = make_service(tmp_path)
    session = service.start(ITEM, "part2")
    assert session.part == "part2_prepare" and session.preparation_started_at == now[0]
    assert session.current_question == cue_question(bank_get_item(ITEM))
    with pytest.raises(ValueError):
        service.answer(session.session_id, "Too early.")
    now[0] += 59
    with pytest.raises(ValueError):
        service.begin_part2(session.session_id)
    now[0] += 1
    assert service.begin_part2(session.session_id).part == "part2"
    session = service.answer(session.session_id, SYNTHETIC_ANSWERS[4])
    assert session.part == "completed"
    assert [a.part for a in session.answers] == [2]


def test_part3_mode_starts_from_bank_and_generates_three_followups(tmp_path):
    service, _ = make_service(tmp_path)
    item = bank_get_item(ITEM)
    session = service.start(ITEM, "part3")
    assert session.part == "part3"
    assert session.current_question == item["part3_question_pool"][0]
    assert [f["source"] for f in session.followups] == ["bank"]
    for text in SYNTHETIC_ANSWERS[5:9]:
        assert session.part == "part3"
        session = service.answer(session.session_id, text)
    assert session.part == "completed"
    assert [a.part for a in session.answers] == [3, 3, 3, 3]
    assert [f["focus_index"] for f in session.followups] == [0, 1, 2, 3]
    assert [f.get("source") for f in session.followups] == ["bank", None, None, None]
    assert len(session.asked_questions) == 4


def test_part3_mode_needs_bank_pool(tmp_path, monkeypatch):
    service, _ = make_service(tmp_path)
    bare = {**bank_get_item(ITEM), "part3_question_pool": [], "part3_topics": []}
    monkeypatch.setattr("agent.service.bank_get_item", lambda _: bare)
    with pytest.raises(ValueError, match="Part 3"):
        service.start(ITEM, "part3")
    assert service.store.session_ids() == []
    assert not list((tmp_path / "traces").glob("*.jsonl"))


def test_full_mode_is_unchanged(tmp_path):
    service, now = make_service(tmp_path)
    session = complete_session(service, now)
    assert session.mode == "full"
    assert [a.part for a in session.answers] == [1, 1, 1, 1, 2, 3, 3, 3, 3]
    assert len(session.followups) == 4 and len(session.asked_questions) == 9


def test_invalid_mode_is_rejected_before_saving(tmp_path):
    service, _ = make_service(tmp_path)
    with pytest.raises(ValueError):
        service.start(ITEM, "part4")
    assert service.store.session_ids() == []
    assert not list((tmp_path / "traces").glob("*.jsonl"))


def test_session_saved_without_mode_loads_as_full(tmp_path):
    service, _ = make_service(tmp_path)
    session = service.start(ITEM)
    legacy = session.model_dump()
    del legacy["mode"]
    assert Session.model_validate(legacy).mode == "full"
    assert service.store.get(session.session_id).mode == "full"
