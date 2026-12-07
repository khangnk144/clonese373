import json
import sqlite3

from agent.config import ROOT
from agent.mock_exam import LISTENING_ORDER, ExamStore, build_paper, public_view
from agent.mock_manifest import load_manifest
from agent.placement.scoring import score_item
from tests.mock_paper_fixtures import three_paper_bank


def test_rotated_paper_two_recovers_cursor_answers_and_notes(tmp_path):
    store = ExamStore(tmp_path / "mock.db")
    view = store.create(1)
    bank = json.loads((ROOT / "data/bank/listening.json").read_text(encoding="utf8"))
    with sqlite3.connect(store.path) as db:
        body, paper = map(json.loads, db.execute("SELECT body,paper FROM exams").fetchone())
        # A paper in the original rotation: Section 4, VOA, Section 1, Section 2.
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


def test_every_paper_has_its_own_four_ordered_recordings(tmp_path):
    bank = three_paper_bank(tmp_path / "bank")
    store = ExamStore(tmp_path / "mock.db", bank_dir=bank)
    manifest = load_manifest(bank)
    seen = set()
    for number in (1, 2, 3):
        view = store.create(number)
        questions = store.update(view["id"], lambda s: s["paper"]["listening"])
        assert len(questions) == 40
        for i, group in enumerate(manifest[number]["listening"]):
            assert group not in seen  # no recording is shared between papers
            seen.add(group)
            for q in questions[i * 10 : (i + 1) * 10]:
                assert q["group"] == group and q["topic"].startswith(f"Section {i + 1} ")
                assert q["audio"].endswith(group + ".mp3")


def test_the_real_paper_one_follows_its_manifest_and_keeps_bank_questions():
    manifest = load_manifest(ROOT / "data/bank")[1]
    bank = {i["item_id"]: i for i in json.loads((ROOT / "data/bank/listening.json").read_text(encoding="utf8"))}
    actual = build_paper(1)["listening"]
    expected = [q for sid in manifest["listening"] for q in bank[sid]["questions"]]
    assert [q["group"] for q in actual[::10]] == manifest["listening"] and len(actual) == 40
    for q, original in zip(actual, expected, strict=True):
        assert all(q[k] == v for k, v in original.items())
        assert q["question_group"]
        if q["question_type"] == "short_answer":
            assert q["question_text"].count("______") == 1 or "______" not in q["question_text"]
            assert score_item(q, {"text": q["answer_key"]})
