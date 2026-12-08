import json
import sqlite3
from types import SimpleNamespace

import pytest

from agent.mock_exam import ExamStore, build_paper, public_view
from agent.placement.scoring import round_half
from tests.mock_paper_fixtures import three_paper_bank

# Paper 1 Reading, 1-based question numbers per group: three passages of 14, 13 and 13 questions.
PAPER_ONE_GROUPS = [
    ("matching_headings", 1, 4), ("matching_information", 5, 7), ("yes_no_not_given", 8, 10),
    ("multiple_choice_multi", 11, 12), ("short_answer_questions", 13, 14),
    ("matching_features", 15, 18), ("matching_sentence_endings", 19, 21),
    ("summary_completion", 22, 24), ("multiple_choice", 25, 27),
    ("true_false_not_given", 28, 30), ("note_completion", 31, 33), ("table_completion", 34, 35),
    ("flow_chart_completion", 36, 38), ("summary_completion", 39, 40),
]


def _enter_reading(store, view):
    cp = SimpleNamespace(revision=view["revision"], cursor=0, answers={}, marks=[],
                         audio_progress={}, confirm_submit=True, timer_action=None)
    return store.save(view["id"], cp)


def test_paper_one_view_has_forty_questions_and_numbered_groups(tmp_path):
    store = ExamStore(tmp_path / "mock.db")
    view = _enter_reading(store, store.create(1))
    assert len(view["questions"]) == 40
    got = [(g["type"], g["first"] + 1, g["last"] + 1) for g in view["question_groups"]]
    assert got == PAPER_ONE_GROUPS
    assert all(g["instruction"] for g in view["question_groups"])
    for q in view["questions"]:
        assert "from the passage for your answer." not in q["question_text"]
        assert q["question_group"] and q["question_id"]


def test_saved_exam_without_groups_still_reopens_and_normalises_legacy_instructions(tmp_path):
    """Exams saved before question groups carry no `groups`; they render through the old path."""
    store = ExamStore(tmp_path / "mock.db")
    key = _enter_reading(store, store.create(1))["id"]
    with sqlite3.connect(store.path) as db:
        paper = json.loads(db.execute("SELECT paper FROM exams").fetchone()[0])
        paper.pop("groups")
        for q in paper["reading"]:
            q.pop("question_group")
        q = paper["reading"][12]
        q["question_text"] = ("Complete the sentences. Choose NO MORE THAN TWO WORDS from the passage"
                              " for your answer. " + q["question_text"])
        db.execute("UPDATE exams SET paper=?", (json.dumps(paper),))

    view = store.update(key, public_view)
    assert view["question_groups"] == []
    shown = view["questions"][12]
    assert shown["task_instruction"] == ("Complete the sentences. Choose NO MORE THAN TWO WORDS "
                                         "from the passage for each answer.")
    assert not shown["question_text"].startswith("Complete")
    assert store.reopen(key)["questions"] == view["questions"]


@pytest.mark.parametrize("number", [1, 2, 3])
def test_reading_paper_is_three_passages_totalling_forty_questions(tmp_path, number):
    bank = three_paper_bank(tmp_path / "bank")
    questions = build_paper(number, bank)["reading"]
    groups = list(dict.fromkeys(q["group"] for q in questions))
    sizes = [sum(q["group"] == g for q in questions) for g in groups]
    assert len(sizes) == 3 and all(8 <= n <= 14 for n in sizes) and sum(sizes) == 40


@pytest.mark.parametrize("correct", [0, 13, 20, 40])
def test_reading_band_is_linear_in_the_actual_question_count(tmp_path, correct):
    store = ExamStore(tmp_path / "mock.db")
    view = _enter_reading(store, store.create(1))
    # Every key (letter, label, option text or typed words) must score through the real scorer.
    keys = [q["answer_key"] for q in build_paper(1)["reading"]]
    n = len(keys)
    answers = {str(i): key for i, key in enumerate(keys[:correct])}
    checkpoint = SimpleNamespace(revision=view["revision"], cursor=0, answers=answers, marks=[],
                                 audio_progress={}, confirm_submit=True, timer_action=None)
    store.save(view["id"], checkpoint)
    assert store.update(view["id"], lambda s: s["scores"]["reading"]) == round_half(9 * correct / n)
