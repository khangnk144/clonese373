"""Gradebook hooks (UC-01 / UC-09): recording, idempotence, masking of pending reviews."""

from types import SimpleNamespace

import pytest

from agent.config import DISCLAIMER
from agent.progress.hooks import (
    ExamGradebook,
    exam_gradebook_for,
    mask_placement,
    record_placement,
)
from agent.progress.store import ProgressStore

NOW = 2_000_000_000.0
EXAM = "exam-1"


@pytest.fixture
def progress(tmp_path):
    return ProgressStore(tmp_path / "p.sqlite3", clock=lambda: NOW)


@pytest.fixture
def book(progress):
    return ExamGradebook(lambda: progress, lambda exam_id: "l-minhanh")


def scores_view(**scores):
    return {"scores": scores, "overall": None, "disclaimer": DISCLAIMER}


# ---- UC-09 -----------------------------------------------------------------------------
def test_record_section_is_idempotent_and_counts_one_activity(book, progress):
    for _ in range(2):
        book.record_section(EXAM, "reading", 6.5)
    records = progress.list_records("l-minhanh")
    assert [(r.uc, r.skill, r.task, r.attempt_ref, r.ai_band) for r in records] == [
        ("uc09", "reading", "section", EXAM, 6.5)]
    acts = progress.activities("l-minhanh", 0, NOW + 1)
    assert [(a.kind, a.count) for a in acts] == [("reading_practice", 1)]


def test_every_skill_maps_to_its_activity(book, progress):
    for skill in ("reading", "listening", "writing", "speaking"):
        book.record_section(EXAM, skill, 6.0)
    kinds = sorted(a.kind for a in progress.activities("l-minhanh", 0, NOW + 1))
    assert kinds == ["listening_practice", "reading_practice", "speaking_practice",
                     "writing_practice"]


def test_recording_failures_are_swallowed(tmp_path):
    def broken():
        raise RuntimeError("db down")

    ExamGradebook(broken, lambda e: "l-a").record_section(EXAM, "reading", 6.0)
    ExamGradebook(lambda: None, lambda e: "l-a").record_section(EXAM, "reading", 6.0)
    assert ExamGradebook(lambda: None, lambda e: "l-a").mask_view(EXAM, {"scores": {}}) == {
        "scores": {}}


def test_unknown_owner_is_not_recorded(progress):
    ExamGradebook(lambda: progress, lambda e: None).record_section(EXAM, "reading", 6.0)
    assert progress.find("uc09", EXAM) == []


def test_a_pending_writing_score_is_masked_and_overall_stays_null(book, progress):
    # a previous visible writing band 1.0+ away makes the new record pending (jump_vs_previous)
    progress.record_score(learner_id="l-minhanh", skill="writing", uc="uc02", attempt_ref="old",
                          task="task2", ai_band=4.5, created_at=NOW - 86400, confidence="high")
    book.record_section("exam-2", "writing", 6.5)
    view = scores_view(reading=6.0, listening=6.5, writing=6.5, speaking=6.0)
    record = progress.find("uc09", "exam-2", skill="writing")[0]
    assert record.review_status == "pending"
    shown = book.mask_view("exam-2", {**view, "overall": 6.5})
    assert shown["scores"]["writing"] is None and shown["overall"] is None
    assert shown["scores"]["reading"] == 6.0
    assert shown["score_status"]["writing"]["label"] == "Đang chờ giáo viên duyệt"
    assert shown["disclaimer"] == DISCLAIMER


def test_review_decisions_change_what_the_learner_sees(book, progress):
    progress.record_score(learner_id="l-minhanh", skill="writing", uc="uc02", attempt_ref="old",
                          task="task2", ai_band=4.5, created_at=NOW - 86400, confidence="high")
    book.record_section(EXAM, "writing", 6.5)
    record = progress.find("uc09", EXAM, skill="writing")[0]
    view = scores_view(reading=6.0, listening=6.0, writing=6.5, speaking=6.0)
    assert book.mask_view(EXAM, view)["overall"] is None
    progress.apply_review(record.record_id, decision="adjust", reviewer_id="t-ha",
                          teacher_band=5.5, note="x")
    shown = book.mask_view(EXAM, view)
    assert shown["scores"]["writing"] == 5.5 and shown["overall"] == 6.0  # mean 5.875 -> 6.0
    assert shown["score_status"]["writing"]["band_source"] == "teacher_adjusted"


def test_a_score_without_a_record_is_recorded_before_it_is_shown(book, progress):
    shown = book.mask_view(EXAM, scores_view(reading=6.0, writing=6.0))
    assert shown["scores"]["reading"] == 6.0
    assert len(progress.find("uc09", EXAM)) == 2


def test_gradebook_bridge_over_app_state(progress):
    owners = {EXAM: "l-a"}
    auth = SimpleNamespace(owner_of=lambda kind, rid: owners.get(rid))
    on = exam_gradebook_for(SimpleNamespace(progress=progress, auth=auth, auth_required=True))
    on.record_section(EXAM, "reading", 6.0)
    off = exam_gradebook_for(SimpleNamespace(progress=progress, auth=auth, auth_required=False))
    off.record_section("exam-local", "reading", 5.0)
    assert progress.find("uc09", EXAM)[0].learner_id == "l-a"
    assert progress.find("uc09", "exam-local")[0].learner_id == "local"


# ---- UC-01 -----------------------------------------------------------------------------
def skill(name, band, confidence="medium"):
    return {"skill": name, "band_estimate": band,
            "band_range": [band - 0.5, band + 0.5] if band is not None else [0.0, 9.0],
            "confidence": confidence if band is not None else "low", "evidence": "x"}


def envelope(**bands):
    skills = [skill(s, bands.get(s)) for s in ("reading", "listening", "writing", "speaking")]
    values = [s["band_estimate"] for s in skills]
    overall = None if None in values else round(sum(values) / 4 * 2) / 2
    return {"status": "ready" if overall is not None else "incomplete",
            "result": {"skills": skills, "overall_estimate": overall,
                       "disclaimer": DISCLAIMER}}


def test_placement_records_one_row_per_measured_skill(progress):
    env = envelope(reading=6.0, listening=6.5, writing=5.5)
    for _ in range(2):  # finalize and result both call the hook
        records = record_placement(progress, "l-a", "att1", env)
    assert sorted(r.skill for r in records) == ["listening", "reading", "writing"]
    stored = progress.find("uc01", "att1")
    assert len(stored) == 3 and {r.uc for r in stored} == {"uc01"}
    assert {r.skill: r.confidence for r in stored}["writing"] == "medium"


def test_placement_hook_ignores_unfinished_attempts(progress):
    assert record_placement(progress, "l-a", "att", {"status": "processing", "result": None}) == []
    assert record_placement(None, "l-a", "att", envelope(reading=6.0)) == []


def test_pending_placement_writing_is_masked_and_overall_nulled(progress):
    progress.record_score(learner_id="l-a", skill="writing", uc="uc02", attempt_ref="old",
                          task="task2", ai_band=4.0, created_at=NOW - 86400, confidence="high")
    env = envelope(reading=6.0, listening=6.0, writing=6.0, speaking=6.0)
    record_placement(progress, "l-a", "att1", env)
    assert progress.find("uc01", "att1", skill="writing")[0].review_status == "pending"
    shown = mask_placement(progress, "att1", env)
    writing = shown["result"]["skills"][2]
    assert writing["band_estimate"] is None and writing["band_range"] == [0.0, 9.0]
    assert writing["band_label"] == "Đang chờ giáo viên duyệt"
    assert shown["result"]["overall_estimate"] is None
    assert shown["result"]["skills"][0]["band_estimate"] == 6.0
    assert env["result"]["skills"][2]["band_estimate"] == 6.0  # the original is untouched


def test_unflagged_placement_is_returned_unchanged(progress):
    env = envelope(reading=6.0, listening=6.0, writing=6.0, speaking=6.0)
    record_placement(progress, "l-a", "att1", env)
    assert mask_placement(progress, "att1", env) is env
    assert mask_placement(None, "att1", env) is env
