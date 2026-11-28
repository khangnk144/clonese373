from itertools import groupby
from types import SimpleNamespace

import pytest

from agent.mock_exam import ExamStore, build_paper, public_view
from agent.placement.scoring import round_half


def test_reading_groups_in_new_and_saved_papers(tmp_path):
    store = ExamStore(tmp_path / "mock.db")
    for number in (1, 2, 3):
        session = store.create(number)
        questions = session["questions"]
        assert 24 <= len(questions) <= 39  # three passages with 8-13 questions each
        groups = [
            list(items) for (passage, rule), items in groupby(
                enumerate(questions, 1),
                key=lambda pair: (pair[1]["group"], pair[1].get("task_instruction")),
            ) if rule
        ]
        ranges = [(items[0][0], items[-1][0]) for items in groups]
        assert ranges == [(11, 13), (24, 26), (36, 37), (38, 39)] if number == 3 else [
            (11, 13), (24, 26), (37, 39)]
        for q in questions:
            assert "from the passage for your answer." not in q["question_text"]
    def legacy_view(state):
        for q in state["paper"]["reading"]:
            if rule := q.pop("task_instruction", None):
                prefix = rule.replace("each answer.", "your answer.").replace(
                    "the sentences.", "the sentence.").replace("the questions.", "the question.")
                q["question_text"] = prefix + " " + q["question_text"]
        return public_view(state)
    assert store.update(session["id"], legacy_view)["questions"] == questions


@pytest.mark.parametrize("number", [1, 2, 3])
def test_reading_paper_is_three_passages_with_8_to_13_questions(number):
    questions = build_paper(number)["reading"]
    groups = list(dict.fromkeys(q["group"] for q in questions))
    sizes = [sum(q["group"] == g for q in questions) for g in groups]
    assert len(sizes) == 3 and all(8 <= n <= 13 for n in sizes)
    assert sum(sizes) == len(questions)


@pytest.mark.parametrize("correct", [0, 13, 20, 39])
def test_reading_band_is_linear_in_the_actual_question_count(tmp_path, correct):
    store = ExamStore(tmp_path / "mock.db")
    view = store.create(1)
    keys = [q["answer_key"] for q in build_paper(1)["reading"]]
    n = len(keys)
    answers = {str(i): key for i, key in enumerate(keys[:correct])}
    # Stand-in for api.mock_routes.Checkpoint (importing it needs fastapi).
    checkpoint = SimpleNamespace(revision=view["revision"], cursor=0, answers=answers, marks=[],
                                 audio_progress={}, confirm_submit=True, timer_action=None)
    store.save(view["id"], checkpoint)
    assert store.update(view["id"], lambda s: s["scores"]["reading"]) == round_half(9 * correct / n)
