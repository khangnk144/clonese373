import sqlite3
from pathlib import Path

import pytest

from agent.progress.store import (
    RETENTION_DAYS,
    ProgressStore,
    RecordNotFound,
    ReviewConflict,
)

DAY = 86400
TINY = Path(__file__).parent / "fixtures" / "tiny_history.json"
NOW = 2_000_000_000.0


@pytest.fixture
def store(tmp_path):
    return ProgressStore(tmp_path / "progress.sqlite3", clock=lambda: NOW)


def score(store, ref, band=6.0, days=0, **kw):
    args = {"learner_id": "l-a", "skill": "writing", "uc": "uc02", "attempt_ref": ref,
            "task": "task2", "ai_band": band, "confidence": "high",
            "created_at": NOW + days * DAY}
    return store.record_score(**{**args, **kw})


def test_record_and_read_back(store):
    r = score(store, "a1", criteria={"task_response": 6.0}, flags=["x"], weaknesses=["w"],
              simulated=True)
    assert r.review_status == "not_required" and r.review_reason is None
    assert store.get_record(r.record_id) == r
    assert r.criteria == {"task_response": 6.0} and r.flags == ["x"] and r.simulated is True
    with pytest.raises(RecordNotFound):
        store.get_record("nope")


def test_idempotent_on_uc_attempt_skill_task(store):
    first = score(store, "a1", band=6.0)
    again = score(store, "a1", band=8.0)  # same key: unchanged
    assert again == first and len(store.list_records("l-a")) == 1
    other_task = score(store, "a1", task="task1")
    assert other_task.record_id != first.record_id
    assert score(store, "a1", task=None).record_id not in (first.record_id, other_task.record_id)
    assert score(store, "a1", skill="speaking", uc="uc02").record_id != first.record_id


@pytest.mark.parametrize("kw", [
    {"skill": "grammar"}, {"uc": "uc99"}, {"task": "task9"}, {"confidence": "sure"},
    {"band": 6.3}, {"band": 9.5}, {"band": -1}, {"band": True}, {"band": "6"},
])
def test_validation(store, kw):
    band = kw.pop("band", 6.0)
    with pytest.raises(ValueError):
        score(store, "a1", band=band, **kw)


def test_review_reasons_assigned_at_record_time(store):
    assert score(store, "a1", escalated=True).review_reason == "moderator_escalated"
    assert score(store, "a2", flags=["off_topic"]).review_reason == "integrity_flag"
    assert score(store, "a3", confidence="low").review_reason == "low_confidence"
    assert score(store, "a4", skill="reading", uc="uc09", confidence="low",
                 task="section").review_status == "not_required"


def test_jump_uses_previous_visible_band_only(store):
    score(store, "a1", band=5.0, days=-10)
    jump = score(store, "a2", band=6.5, days=-5)
    assert jump.review_status == "pending" and jump.review_reason == "jump_vs_previous"
    # pending is invisible: the next score compares against 5.0, not 6.5
    assert score(store, "a3", band=5.5, days=-1).review_status == "not_required"
    store.apply_review(jump.record_id, decision="adjust", reviewer_id="t-ha", teacher_band=6.0)
    assert score(store, "a4", band=6.0, days=0).review_status == "not_required"  # vs 5.5
    assert score(store, "a5", band=7.5, days=1).review_reason == "jump_vs_previous"  # vs 6.0


def test_jump_is_per_learner_and_skill(store):
    score(store, "a1", band=4.0, days=-3)
    assert score(store, "b1", band=7.0, learner_id="l-b").review_status == "not_required"
    assert score(store, "s1", band=7.0, skill="speaking", uc="uc03",
                 task="full").review_status == "not_required"


def test_apply_review_paths(store):
    def pending(ref):
        return score(store, ref, escalated=True)

    approve = pending("a1")
    old, new = store.apply_review(approve.record_id, decision="approve", reviewer_id="t-ha",
                                  note="  ok  ")
    assert old["review_status"] == "pending" and old["visible_band"] is None
    assert new == {"review_status": "approved", "visible_band": 6.0, "ai_band": 6.0,
                   "teacher_band": None}
    done = store.get_record(approve.record_id)
    assert done.reviewed_by == "t-ha" and done.reviewed_at == NOW and done.teacher_note == "ok"

    adjust = pending("a2")
    _, new = store.apply_review(adjust.record_id, decision="adjust", reviewer_id="t-ha",
                                teacher_band=5.5)
    assert new["visible_band"] == 5.5 and new["ai_band"] == 6.0

    reject = pending("a3")
    _, new = store.apply_review(reject.record_id, decision="reject", reviewer_id="t-ha",
                                teacher_band=8.0)
    assert new["visible_band"] is None and new["teacher_band"] is None
    assert store.get_record(reject.record_id).ai_band == 6.0


def test_apply_review_rules(store):
    pending = score(store, "a1", escalated=True)
    for bad in (None, 5.3, 9.5, -0.5):
        with pytest.raises(ValueError):
            store.apply_review(pending.record_id, decision="adjust", reviewer_id="t",
                               teacher_band=bad)
    with pytest.raises(ValueError):
        store.apply_review(pending.record_id, decision="maybe", reviewer_id="t")
    assert store.get_record(pending.record_id).review_status == "pending"
    store.apply_review(pending.record_id, decision="approve", reviewer_id="t")
    with pytest.raises(ReviewConflict):
        store.apply_review(pending.record_id, decision="reject", reviewer_id="t")
    plain = score(store, "a2")
    with pytest.raises(ReviewConflict):
        store.apply_review(plain.record_id, decision="approve", reviewer_id="t")
    with pytest.raises(RecordNotFound):
        store.apply_review("nope", decision="approve", reviewer_id="t")


def test_list_filters_and_pending(store):
    score(store, "a1", days=-30)
    score(store, "a2", days=-10, escalated=True)
    score(store, "a3", days=-1, skill="speaking", uc="uc03", task="full")
    score(store, "b1", learner_id="l-b", escalated=True)
    assert [r.attempt_ref for r in store.list_records("l-a")] == ["a1", "a2", "a3"]
    assert [r.attempt_ref for r in store.list_records("l-a", skill="speaking")] == ["a3"]
    assert [r.attempt_ref for r in store.list_records(
        "l-a", since=NOW - 15 * DAY, until=NOW - 5 * DAY)] == ["a2"]
    assert [r.attempt_ref for r in store.pending_for_learners(["l-a", "l-b"])] == ["a2", "b1"]
    assert [r.attempt_ref for r in store.pending_for_learners(["l-b"])] == ["b1"]
    assert store.pending_for_learners([]) == []


def test_targets_and_activities(store):
    assert store.get_weekly_targets("l-a") is None
    store.set_weekly_targets("l-a", {"writing": 2, "vocab_reviews": 30}, "t-ha")
    store.set_weekly_targets("l-a", {"writing": 3}, "t-ha")
    assert store.get_weekly_targets("l-a") == {"writing": 3}
    with pytest.raises(ValueError):
        store.set_weekly_targets("l-a", {"writing": -1}, "t-ha")
    store.record_activity("l-a", "vocab_review", 12, at=NOW - 3 * DAY)
    store.record_activity("l-a", "writing_practice")
    store.record_activity("l-b", "vocab_review", 5)
    assert [(a.kind, a.count) for a in store.activities("l-a", NOW - 4 * DAY, NOW)] == [
        ("vocab_review", 12), ("writing_practice", 1)]
    assert len(store.activities("l-a", NOW - 1 * DAY, NOW)) == 1
    with pytest.raises(ValueError):
        store.record_activity("l-a", "dancing")
    with pytest.raises(ValueError):
        store.record_activity("l-a", "vocab_review", 0)


def test_retention_deletes_old_rows_on_open(tmp_path):
    path = tmp_path / "p.sqlite3"
    first = ProgressStore(path, clock=lambda: NOW)
    score(first, "old", days=-(RETENTION_DAYS + 1))
    score(first, "new", days=-(RETENTION_DAYS - 1))
    first.record_activity("l-a", "vocab_review", at=NOW - (RETENTION_DAYS + 1) * DAY)
    reopened = ProgressStore(path, clock=lambda: NOW)
    assert [r.attempt_ref for r in reopened.list_records("l-a")] == ["new"]
    assert reopened.activities("l-a") == []


def test_delete_learner(store):
    score(store, "a1")
    score(store, "b1", learner_id="l-b")
    store.set_weekly_targets("l-a", {"writing": 1}, "t")
    store.record_activity("l-a", "vocab_review", 2)
    assert store.delete_learner("l-a") == 3
    assert store.counts("l-a") == {"score_records": 0, "weekly_targets": 0, "activities": 0}
    assert len(store.list_records("l-b")) == 1
    assert store.delete_learner("l-a") == 0


def test_seed_from_file_is_idempotent_and_keeps_teacher_edits(store):
    assert store.seed_from_file(TINY, now=NOW) == 1 + 2 + 4
    assert store.seed_from_file(TINY, now=NOW + 5 * DAY) == 0
    records = {r.record_id: r for r in store.list_records("l-a")}
    assert set(records) == {"seed-a-01", "seed-a-02", "seed-a-03", "seed-a-04"}
    assert records["seed-a-01"].created_at == NOW - 40 * DAY and records["seed-a-01"].simulated
    adjusted = records["seed-a-02"]
    assert adjusted.review_status == "adjusted" and adjusted.teacher_band == 6.0
    assert adjusted.reviewed_at == NOW - 4 * DAY and adjusted.reviewed_by == "t-ha"
    assert [r.record_id for r in store.pending_for_learners(["l-a"])] == ["seed-a-03"]
    assert store.get_weekly_targets("l-a") == {"writing": 2, "speaking": 1}
    store.set_weekly_targets("l-a", {"writing": 5}, "t-ha")
    store.seed_from_file(TINY, now=NOW)
    assert store.get_weekly_targets("l-a") == {"writing": 5}
    assert len(store.activities("l-a")) == 2


def test_seed_rejects_bad_data(store, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"records": [{"record_id": "x", "learner_id": "l", "skill": "reading", '
                   '"uc": "uc09", "ai_band": 6.0, "review_status": "pending"}]}')
    with pytest.raises(ValueError):
        store.seed_from_file(bad)


def test_store_opens_with_plain_sqlite_schema(store):
    with sqlite3.connect(store.path) as db:
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"score_records", "weekly_targets", "activities"} <= names


def test_find_returns_record_of_attempt(store):
    r = score(store, "a1")
    assert store.find_one("uc02", "a1") == r
    assert store.find_one("uc02", "a1", skill="writing", task="task2") == r
    assert store.find_one("uc02", "a1", skill="speaking") is None
    assert store.find_one("uc02", "a1", task="task1") is None
    assert store.find_one("uc07", "a1") is None
