from itertools import groupby

from agent.mock_exam import ExamStore, public_view


def test_reading_groups_in_new_and_saved_papers(tmp_path):
    store = ExamStore(tmp_path / "mock.db")
    for number in (1, 2, 3):
        session = store.create(number)
        questions = session["questions"]
        assert len(questions) == 40
        groups = [
            list(items) for (passage, rule), items in groupby(
                enumerate(questions, 1),
                key=lambda pair: (pair[1]["group"], pair[1].get("task_instruction")),
            ) if rule
        ]
        ranges = [(items[0][0], items[-1][0]) for items in groups]
        assert ranges == ([(11, 13), (24, 26), (36, 37), (38, 40)] if number == 3 else [(11, 13), (24, 26), (37, 40)])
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
