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


def test_booking_form_keys_and_existing_answers(tmp_path):
    from agent.mock_exam import booking_form
    from agent.placement.scoring import score_item

    item = json.loads((ROOT / "data/bank/listening.json").read_text(encoding="utf8"))[1]
    answers = {str(i): q["answer_key"] for i, q in enumerate(item["questions"])}
    assert booking_form(item["questions"], answers)
    assert not booking_form(item["questions"], answers)
    store = ExamStore(tmp_path / "mock.db")
    for number in (1, 2, 3):
        view = store.create(number)
        questions = store.update(view["id"], lambda s: s["paper"]["listening"][:10])
        assert len(questions) == 10
        for i, q in enumerate(questions):
            assert q["question_text"].count("______") == 1 and not q["options"]
            assert q["question_type"] == "short_answer" and q["word_limit"] == 1
            assert score_item(q, {"text": answers[str(i)]})
