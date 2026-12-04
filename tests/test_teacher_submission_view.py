"""UC-10: a teacher reads the learner's own work behind a score (GET /api/teacher/reviews/{id}/
submission): class scoping, audit by ids only, the per-use-case sources and the demo entries."""

import json
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from agent.mock_exam import ExamStore  # noqa: E402
from agent.models import Answer, Session  # noqa: E402
from agent.reports.submission import NOTE_DEMO, NOTE_GONE, Sources  # noqa: E402
from agent.storage import Store  # noqa: E402
from agent.writing.models import WritingAttempt  # noqa: E402
from agent.writing.storage import WritingStore  # noqa: E402
from tests.report_api_support import ApiEnv  # noqa: E402

ESSAY = ("Many employees buy lunch outside because the canteen menu rarely changes.\n\n"
         "Employers could ask staff what they would like to eat every month.")
PROMPT = "Why do some employees avoid the staff canteen? What could employers do?"
NOT_FOUND = {"detail": "Không tìm thấy."}


@pytest.fixture()
def env(tmp_path):
    env = ApiEnv(tmp_path)
    env.writing = WritingStore(tmp_path / "writing.sqlite3")
    env.speaking = Store(tmp_path / "speaking-sessions.sqlite3")
    env.exams = ExamStore(tmp_path / "mock.sqlite3", trace_dir=tmp_path / "exam-traces")
    env.app.state.submission_sources = Sources(
        writing=lambda: env.writing, panel=lambda: None, speaking=lambda: env.speaking,
        exam=lambda: env.exams)
    return env


def url(record_id):
    return f"/api/teacher/reviews/{record_id}/submission"


def real_writing_record(env, learner="l-ducthinh", attempt_id="att-1", store=True):
    if store:
        env.writing.create(WritingAttempt(
            attempt_id=attempt_id, item_id="wt2-x", bank_item={"prompt": PROMPT},
            bank_version="v1", essay=ESSAY, status="completed", created_at=time.time()))
    return env.progress.record_score(
        learner_id=learner, skill="writing", uc="uc02", attempt_ref=attempt_id, task="task2",
        ai_band=5.0, confidence="low")


def test_class_teacher_reads_the_real_uc02_essay(env):
    record = real_writing_record(env)
    response = env.client("co.lan").get(url(record.record_id))
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True and body["note"] is None
    assert (body["record_id"], body["uc"], body["skill"], body["task"]) == (
        record.record_id, "uc02", "writing", "task2")
    (part,) = body["parts"]
    assert part["title"] == "Task 2" and part["kind"] == "essay" and part["prompt"] == PROMPT
    assert part["text"] == ESSAY and part["word_count"] == len(ESSAY.split()) and not part["turns"]


def test_view_is_audited_by_ids_and_never_carries_text(env):
    record = real_writing_record(env)
    assert env.client("co.lan").get(url(record.record_id)).status_code == 200
    (entry,) = [e for e in env.audit.query() if e.action == "view_attempt"]
    assert entry.actor_id == "t-lan" and entry.target_learner_id == "l-ducthinh"
    assert (entry.resource_kind, entry.resource_id) == ("uc02", "att-1")
    dump = json.dumps([e.model_dump() for e in env.audit.query()], ensure_ascii=False)
    assert "canteen" not in dump and PROMPT not in dump


def test_other_class_teacher_gets_the_same_404_as_missing_and_is_audited(env):
    record = real_writing_record(env)
    ha = env.client("co.ha")
    other, missing = ha.get(url(record.record_id)), ha.get(url("no-such-record"))
    assert other.status_code == missing.status_code == 404
    assert other.json() == missing.json() == NOT_FOUND
    denied = [e for e in env.audit.query() if e.action == "access_denied"]
    assert sorted(e.reason for e in denied) == ["not_found", "other_class"]
    scoped = next(e for e in denied if e.reason == "other_class")
    assert scoped.target_learner_id == "l-ducthinh" and scoped.actor_id == "t-ha"
    assert "view_attempt" not in env.actions()


def test_learner_and_anonymous_are_refused(env):
    record = real_writing_record(env)
    assert env.client().get(url(record.record_id)).status_code == 401
    assert env.client("ducthinh").get(url(record.record_id)).status_code == 403
    assert "view_attempt" not in env.actions()


def test_deleted_attempt_is_unavailable_not_an_error(env):
    record = real_writing_record(env, store=False)  # never stored / already deleted
    body = env.client("co.lan").get(url(record.record_id)).json()
    assert body["available"] is False and body["note"] == NOTE_GONE and body["parts"] == []
    assert "view_attempt" in env.actions()


def test_seeded_demo_essay_comes_from_the_demo_file(env):
    body = env.client("co.lan").get(url("seed-ducthinh-19")).json()
    assert body["available"] is True and body["uc"] == "uc02"
    (part,) = body["parts"]
    assert part["kind"] == "essay" and 230 <= part["word_count"] <= 280 and part["prompt"]
    other = env.client("co.lan").get(url("seed-khanhlinh-20")).json()
    assert other["parts"][0]["word_count"] > 250 and other["uc"] == "uc07"


def test_seeded_demo_speaking_is_grouped_by_part(env):
    body = env.client("co.ha").get(url("seed-thuytien-20")).json()
    assert body["available"] is True and body["skill"] == "speaking"
    assert [p["title"] for p in body["parts"]] == ["Part 1", "Part 2", "Part 3"]
    turns = [t for p in body["parts"] for t in p["turns"]]
    assert 8 <= len(turns) <= 10 and all(t["question"] and t["answer"] for t in turns)
    assert {p["kind"] for p in body["parts"]} == {"turns"}


def test_seeded_record_without_a_demo_entry_says_so(env):
    records = env.progress.list_records("l-ducthinh", skill="writing")
    plain = next(r for r in records if r.simulated and r.record_id != "seed-ducthinh-19")
    body = env.client("co.lan").get(url(plain.record_id)).json()
    assert body["available"] is False and body["note"] == NOTE_DEMO


def test_uc03_turns_are_grouped_by_part(env):
    session = Session(
        session_id="sess-1", mode="full", item_id="sp-x", bank_item={}, bank_version="v1",
        part="completed", current_question="", created_at=time.time(),
        answers=[Answer(turn_id=1, part=1, question="Q1?", text="A1."),
                 Answer(turn_id=2, part=1, question="Q2?", text="A2."),
                 Answer(turn_id=3, part=3, question="Q3?", text="A3.")])
    env.speaking.save_attempt(session)
    record = env.progress.record_score(
        learner_id="l-khanhlinh", skill="speaking", uc="uc03", attempt_ref="sess-1",
        task="full", ai_band=6.0, confidence="medium")
    body = env.client("co.lan").get(url(record.record_id)).json()
    assert [p["title"] for p in body["parts"]] == ["Part 1", "Part 3"]
    assert body["parts"][0]["turns"] == [{"part": 1, "question": "Q1?", "answer": "A1."},
                                         {"part": 1, "question": "Q2?", "answer": "A2."}]
    assert env.client("co.ha").get(url(record.record_id)).status_code == 404


def exam_record(env, skill, answers):
    exam = env.exams.create(1)
    env.exams.update(exam["id"], lambda s: s["answers"].__setitem__(skill, answers))
    record = env.progress.record_score(
        learner_id="l-ducthinh", skill=skill, uc="uc09", attempt_ref=exam["id"], task="section",
        ai_band=5.5, confidence="medium")
    return exam, record


def test_uc09_writing_gives_both_tasks(env):
    exam, record = exam_record(env, "writing", {"0": "Task one text here.", "1": "Task two essay."})
    body = env.client("co.lan").get(url(record.record_id)).json()
    assert [p["title"] for p in body["parts"]] == ["Task 1", "Task 2"]
    assert [p["text"] for p in body["parts"]] == ["Task one text here.", "Task two essay."]
    assert all(p["prompt"] for p in body["parts"])
    env.exams.delete_by_ids([exam["id"]])
    gone = env.client("co.lan").get(url(record.record_id)).json()
    assert gone["available"] is False and gone["note"] == NOTE_GONE


def test_uc09_speaking_gives_answered_turns_by_part(env):
    _, record = exam_record(env, "speaking", {"0": "My first answer.", "5": "A later answer."})
    body = env.client("co.lan").get(url(record.record_id)).json()
    turns = [t for p in body["parts"] for t in p["turns"]]
    assert [t["answer"] for t in turns] == ["My first answer.", "A later answer."]
    assert turns[0]["part"] == 1 and all(t["question"] for t in turns)


def test_reading_an_exam_writes_nothing_and_keeps_its_retention_clock(env):
    import sqlite3

    exam, record = exam_record(env, "writing", {"0": "Text.", "1": "Essay."})

    def stored():
        with sqlite3.connect(env.exams.path) as db:
            return db.execute("SELECT body, updated_at FROM exams WHERE id=?",
                              (exam["id"],)).fetchone()

    before = stored()
    assert env.client("co.lan").get(url(record.record_id)).status_code == 200
    assert stored() == before
