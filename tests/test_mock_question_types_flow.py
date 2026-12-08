"""New answer shapes end to end: checkpoint, pause/resume, submit lock, hidden keys (no FastAPI)."""

import json
import sqlite3

import pytest

from agent.mock_exam import VISIBLE_QUESTION_FIELDS, Checkpoint, ExamStore, build_paper

FORBIDDEN = {"answer_key", "accepted_answers", "evidence_span", "explanation", "transcript",
             "changes", "key_features", "difficulty_review", "verification"}


def keys_in(value, found=None):
    found = set() if found is None else found
    if isinstance(value, dict):
        found |= value.keys()
        for v in value.values():
            keys_in(v, found)
    elif isinstance(value, list):
        for v in value:
            keys_in(v, found)
    return found


def cp(view, submit=False, **changes):
    fields = {k: view[k] for k in ("revision", "skill", "answers", "cursor", "marks")}
    return Checkpoint(**(fields | changes), confirm_submit=submit)


@pytest.fixture
def clock():
    return [1000.0]


@pytest.fixture
def store(tmp_path, clock):
    return ExamStore(tmp_path / "mock.db", lambda: clock[0], trace_dir=tmp_path / "traces")


def test_no_answer_key_or_evidence_ever_reaches_the_client(store):
    view = store.create(1)
    while view["skill"] in ("reading", "listening", "writing", "speaking"):
        assert not keys_in(view) & FORBIDDEN, view["skill"]
        assert all(set(q) <= VISIBLE_QUESTION_FIELDS for q in view["questions"])
        view = store.save(view["id"], cp(view, True))
    assert not keys_in(view) & FORBIDDEN


def test_the_view_text_contains_none_of_the_reading_answer_texts_outside_the_passage(store):
    view = store.create(1)
    paper = build_paper(1)["reading"]
    blob = json.dumps([{k: v for k, v in q.items() if k != "material"} for q in view["questions"]],
                      ensure_ascii=False)
    for q in paper:
        for hidden in (q.get("evidence_span"), q.get("explanation")):
            if hidden:
                assert hidden not in blob


def test_multi_matching_and_completion_answers_survive_pause_reopen_and_submit(store, clock):
    view = store.create(1)
    assert view["skill"] == "listening"
    assert all(g["item_id"].startswith("ls-") for g in view["question_groups"])
    view = store.save(view["id"], cp(view, True))  # submit Listening -> Reading
    assert view["skill"] == "reading"
    answers = {"0": "iv", "10": "C", "11": "A", "12": "waterproof membrane", "13": "plovers",
               "21": "gestures", "27": "False"}  # "gestures" is wrong: a box question wants the letter
    clock[0] += 30
    view = store.save(view["id"], cp(view, cursor=11, answers=answers, timer_action="pause"))
    remaining = view["remaining"]
    clock[0] += 86400  # the browser stays closed for a day
    restored = store.reopen(view["id"])
    assert restored["paused"] and abs(restored["remaining"] - remaining) <= 5
    assert restored["answers"] == answers and restored["cursor"] == 11
    assert restored["question_groups"] == view["question_groups"]
    view = store.save(view["id"], cp(restored, timer_action="resume"))
    assert view["answers"] == answers
    view = store.save(view["id"], cp(view, True))  # submit Reading
    assert view["skill"] == "writing"
    assert view["answers"] == {}  # the submitted part's answers are not shown again
    score = store.update(view["id"], lambda s: s["scores"]["reading"])
    # correct: 0 (iv), 10+11 (A and C, order-free), 12, 13 and 27 = 6 of 40 -> 9*6/40 = 1.35 -> 1.5
    assert score == 1.5
    with pytest.raises(ValueError, match="đã nộp"):
        store.save(view["id"], cp(view, skill="reading"))


def test_choose_two_letters_in_the_other_order_still_score(store):
    view = store.create(1)
    view = store.save(view["id"], cp(view, True))
    view = store.save(view["id"], cp(view, True, answers={"10": "C", "11": "A"}))
    assert store.update(view["id"], lambda s: s["scores"]["reading"]) == 0.5  # 2 of 40


def test_old_exam_with_plain_question_types_scores_unchanged(store):
    view = store.create(1)
    key = store.save(view["id"], cp(view, True))["id"]
    legacy = [
        {"question_type": "multiple_choice", "answer_key": "B. x", "options": ["A. y", "B. x"],
         "question_text": "Pick one.", "group": "g", "topic": "t", "material": "m"},
        {"question_type": "short_answer", "answer_key": "farm", "word_limit": 1,
         "question_text": "On a small ______", "group": "g", "topic": "t", "material": "m"}]
    with sqlite3.connect(store.path) as db:  # update() persists only the body, so write the paper
        paper = json.loads(db.execute("SELECT paper FROM exams WHERE id=?", (key,)).fetchone()[0])
        paper["reading"] = legacy
        paper.pop("groups")
        db.execute("UPDATE exams SET paper=? WHERE id=?", (json.dumps(paper), key))
    view = store.reopen(key)
    assert len(view["questions"]) == 2 and view["question_groups"] == []
    store.save(key, cp(view, True, answers={"0": "B. x", "1": "Farm"}))
    assert store.update(key, lambda s: s["scores"]["reading"]) == 9.0
