import json
import sqlite3

from agent.config import ROOT
from agent.mock_exam import LISTENING_ORDER, ExamStore, public_view


def test_rotated_paper_two_recovers_cursor_answers_and_notes(tmp_path):
    store = ExamStore(tmp_path / "mock.db")
    view = store.create(2)
    bank = json.loads((ROOT / "data/bank/listening.json").read_text(encoding="utf8"))
    with sqlite3.connect(store.path) as db:
        body, paper = map(json.loads, db.execute("SELECT body,paper FROM exams").fetchone())
        # Paper 2 in the original rotation: Section 4, VOA, Section 1, Section 2.
        paper["listening"] = [
            dict(q, group=x["item_id"], topic=x["topic"], audio=x["audio_url"])
            for x in [bank[4], *bank[:3]]
            for q in x["questions"]
        ]
        body.pop("paused")  # Stored before the 40-minute Listening clock.
        body.update(
            skill="listening",
            cursor=6,
            remaining=1698,
            answers={"listening": {"6": "night", "10": "retired", "20": "booking"}},
            marks={"listening": [dict(target="q6", start=0, end=3, note="my note")]},
        )
        db.execute("UPDATE exams SET body=?, paper=?", (json.dumps(body), json.dumps(paper)))
    fixed = store.update(view["id"], public_view)
    assert [q["group"] for q in fixed["questions"][::10]] == list(LISTENING_ORDER)
    assert fixed["answers"] == {"36": "night", "0": "booking"}
    assert fixed["cursor"] == 36 and fixed["remaining"] == 2298
    assert fixed["marks"][0]["target"] == "q36"
    assert store.update(view["id"], public_view) == fixed
    assert store.update(view["id"], lambda s: s["previous_listening"]["answers"]["10"]) == "retired"


def test_new_papers_have_four_ordered_recordings(tmp_path):
    store = ExamStore(tmp_path / "mock.db")
    for number in (1, 2, 3):
        view = store.create(number)
        questions = store.update(view["id"], lambda s: s["paper"]["listening"])
        assert len(questions) == 40
        for i, group in enumerate(LISTENING_ORDER):
            for q in questions[i * 10 : (i + 1) * 10]:
                assert q["group"] == group and q["topic"].startswith(f"Section {i + 1} ")
                assert q["audio"].endswith(group + ".mp3")


def test_mock_uses_published_bank_questions():
    from agent.mock_exam import build_paper
    from agent.placement.scoring import score_item

    bank = json.loads((ROOT / "data/bank/listening.json").read_text(encoding="utf8"))
    expected = [q for item in bank if item.get("mock_listening_part") for q in item["questions"]]
    for number in (1, 2, 3):
        actual = build_paper(number)["listening"]
        assert len(actual) == len(expected) == 40
        for q, original in zip(actual, expected, strict=True):
            assert all(q[k] == v for k, v in original.items())
            assert q["task_instruction"]
            if q["question_type"] == "short_answer":
                assert q["question_text"].count("______") == 1
                assert score_item(q, {"text": q["answer_key"]})
