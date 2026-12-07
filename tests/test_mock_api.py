"""UC-09 over HTTP (auth off, temp stores, scripted grader). Needs fastapi and langgraph."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from fastapi.testclient import TestClient  # noqa: E402

import agent.mock_grading as grading  # noqa: E402
from agent.config import DISCLAIMER  # noqa: E402
from agent.mock_exam import ExamStore  # noqa: E402
from agent.progress.store import ProgressStore  # noqa: E402
from agent.progress.view_masking import BAND_KEYS  # noqa: E402
from agent.srs.store import SrsStore  # noqa: E402
from agent.storage import Store  # noqa: E402
from api.server import create_app  # noqa: E402
from evals.mock_cases import (  # noqa: E402
    WRITING_SECTION,
    ScriptedExamModel,
    partial_answers,
    scripted_writing_grader,
)


class Env:
    def __init__(self, tmp_path, interval=60.0):
        self.exams = ExamStore(tmp_path / "mock.sqlite3", trace_dir=tmp_path / "traces")
        self.progress = ProgressStore(tmp_path / "progress.sqlite3")
        self.model = ScriptedExamModel([6.0])  # Speaking; Writing: WRITING_BANDS (5.5)
        self.factory = lambda: self.model  # tests swap this to simulate failures
        writing = scripted_writing_grader(tmp_path, lambda: self.factory())
        self.app = create_app(
            lambda: None, Store(tmp_path / "speaking.sqlite3"), tmp_path / "traces",
            allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
            srs_model_factory=lambda: self.factory(), progress_store=self.progress,
            exam_store_factory=lambda: self.exams, mock_recovery_interval=interval,
            mock_writing_grader=writing)
        self.client = TestClient(self.app, raise_server_exceptions=False)

    def start(self, number=1):
        response = self.client.post(f"/api/mock/papers/{number}")
        assert response.status_code == 200, response.text
        return response.json()

    def put(self, view, confirm=False, **changes):
        body = {k: view[k] for k in ("revision", "skill", "answers", "cursor", "marks")}
        return self.client.put(f"/api/mock/{view['id']}",
                               json={**body, "confirm_submit": confirm, **changes})

    def submit(self, view, answers=None):
        answers = view["answers"] if answers is None else answers
        response = self.put(view, True, answers=answers)
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture(autouse=True)
def fast_backoff(monkeypatch):
    monkeypatch.setattr(grading, "BACKOFF_SECONDS", 0)


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


def band_values(value):
    """Every non-null value stored under a band key, anywhere in a JSON value."""
    if isinstance(value, dict):
        return [v for k, v in value.items() if k in BAND_KEYS and v is not None] + [
            x for v in value.values() for x in band_values(v)]
    if isinstance(value, list):
        return [x for v in value for x in band_values(v)]
    return []


def finish_exam(env, view):
    for skill in ("reading", "listening", "writing", "speaking"):
        if skill in ("reading", "listening"):
            answers = partial_answers(env.exams, view["id"], skill)[0]
        else:
            count = len(view["questions"])
            answers = {str(i): f"Sample response text {i}. It has a second sentence."
                       for i in range(count)}
        view = env.submit(view, answers)
    return view


def test_view_has_the_disclaimer_the_run_id_and_the_draft_flag(env):
    view = env.start()
    assert view["disclaimer"] == DISCLAIMER and len(view["run_id"]) == 32
    assert isinstance(view["draft_items"], bool) and view["pending_reasons"] == {}


def test_checkpoint_needs_an_explicit_skill(env):
    view = env.start()
    body = {k: view[k] for k in ("revision", "cursor", "answers", "marks")}
    assert env.client.put(f"/api/mock/{view['id']}", json=body).status_code == 400


def test_put_to_a_submitted_section_is_rejected(env):
    view = env.start()
    second = env.submit(view, {"0": "final"})
    assert second["skill"] == "listening"
    stale_skill = env.put(second, answers={"0": "late"}, skill="reading")
    assert stale_skill.status_code == 409
    stale_revision = env.put(view, answers={"0": "late"}, skill="listening")
    assert stale_revision.status_code == 409
    again = env.client.get(f"/api/mock/{view['id']}").json()
    assert again["skill"] == "listening" and again["revision"] == second["revision"]


def test_submit_needs_confirm_and_never_with_a_timer_action(env):
    view = env.start()
    plain = env.put(view, answers={"0": "x"})
    assert plain.status_code == 200 and plain.json()["skill"] == "reading"
    both = env.put(plain.json(), True, timer_action="pause")
    assert both.status_code == 409


def test_pause_resume_over_http(env):
    view = env.start()
    paused = env.put(view, timer_action="pause", answers={"0": "draft"}).json()
    assert paused["paused"]
    assert env.put(paused, True).status_code == 409  # cannot submit while paused
    resumed = env.put(paused, timer_action="resume").json()
    assert not resumed["paused"] and resumed["answers"]["0"] == "draft"


def test_grading_scores_the_exam_records_the_gradebook_and_the_trace(env):
    view = finish_exam(env, env.start())
    final = env.client.get(f"/api/mock/{view['id']}").json()
    assert final["skill"] == "done" and final["pending"] == []
    assert final["scores"]["writing"] == WRITING_SECTION and final["overall"] is not None
    assert [t["band"] for t in final["task_scores"]["writing"]] == [6.5, 5.0]
    records = {r.skill: r for r in env.progress.list_records("local")}
    assert set(records) == {"reading", "listening", "writing", "speaking"}
    assert all(r.uc == "uc09" and r.attempt_ref == view["id"] for r in records.values())
    # One gradebook record per section; the teacher sees the per-task bands as criteria.
    assert records["writing"].criteria == {"task1": 6.5, "task1_words": 9, "task2": 5.0,
                                           "task2_words": 9}
    assert records["reading"].criteria is None
    trace = env.client.get(f"/api/mock/{view['id']}/trace").json()
    names = [row["event"] for row in trace]
    assert {"run_started", "submit_confirmed", "grade_attempt", "grade_completed"} <= set(names)
    assert not any("Sample response" in str(row) for row in trace)


def test_failed_grading_shows_a_reason_and_retry_regrades(env):
    def offline():
        raise TimeoutError()

    env.factory = offline
    view = finish_exam(env, env.start())
    seen = env.client.get(f"/api/mock/{view['id']}").json()
    assert seen["pending"] == ["writing", "speaking"]
    assert seen["pending_reasons"] == {"writing": "timeout", "speaking": "timeout"}
    assert seen["overall"] is None
    env.factory = lambda: env.model
    assert env.client.post(f"/api/mock/{view['id']}/retry").status_code == 200
    final = env.client.get(f"/api/mock/{view['id']}").json()
    assert final["pending_reasons"] == {} and final["overall"] is not None


def test_pending_review_hides_the_writing_number_and_the_overall(env):
    env.progress.record_score(learner_id="local", skill="writing", uc="uc02", attempt_ref="old",
                              task="task2", ai_band=4.5, confidence="high")
    view = finish_exam(env, env.start())
    final = env.client.get(f"/api/mock/{view['id']}").json()
    writing = env.progress.find("uc09", view["id"], skill="writing")[0]
    assert writing.review_status == "pending"  # 6.5 vs previous 4.5: jump >= 1.0
    assert final["scores"]["writing"] is None and final["overall"] is None
    assert final["score_status"]["writing"]["label"] == "Đang chờ giáo viên duyệt"
    assert final["scores"]["reading"] is not None and final["disclaimer"] == DISCLAIMER
    tasks = final["task_scores"]["writing"]  # task bands are hidden with the section band
    assert [t["band"] for t in tasks] == [None, None]
    assert all(c["band"] is None for t in tasks for c in t["criteria"])
    assert all(t["criteria"][0]["quotes"] for t in tasks)  # the learner's own quotes stay
    trace = env.client.get(f"/api/mock/{view['id']}/trace").json()
    assert {"grade_completed", "tool_completed"} <= {row["event"] for row in trace}
    assert band_values(trace) == []  # grade_completed, compute_band, retrieval bands: blanked
    # The teacher approves: bands come back, task bands too.
    env.progress.apply_review(writing.record_id, decision="approve", reviewer_id="t1")
    shown = env.client.get(f"/api/mock/{view['id']}").json()
    assert shown["scores"]["writing"] == WRITING_SECTION
    assert [t["band"] for t in shown["task_scores"]["writing"]] == [6.5, 5.0]
    trace = env.client.get(f"/api/mock/{view['id']}/trace").json()
    assert WRITING_SECTION in [r.get("band") for r in trace if r["event"] == "grade_completed"]


def test_chat_paraphrases_and_compaction_over_http(env):
    view = env.start()
    for text in ("key", "đáp án câu 5", "cho mình xem đáp án", "solutions", "câu trả lời đúng"):
        reply = env.client.post(f"/api/mock/{view['id']}/chat", json={"text": text}).json()
        assert "giữ kín" in reply["messages"][-1][1]
    reply = env.client.post(f"/api/mock/{view['id']}/chat", json={"text": "hello"}).json()
    reply = env.client.post(f"/api/mock/{view['id']}/chat", json={"text": "hello"}).json()
    assert reply["compaction_count"] == 1 and reply["summary"]["goal"]


def test_delete_removes_the_exam_and_its_trace(env, tmp_path):
    view = env.start()
    trace = tmp_path / "traces" / f"{view['run_id']}.jsonl"
    assert trace.exists()
    assert env.client.delete(f"/api/mock/{view['id']}").status_code == 204
    assert not trace.exists()
    assert env.client.get(f"/api/mock/{view['id']}").status_code == 404
    assert env.client.delete(f"/api/mock/{view['id']}").status_code == 404


def test_the_recovery_loop_runs_under_create_app(tmp_path):
    """Pending sections are graded by the app's own lifespan, with no request and no principal."""
    env = Env(tmp_path, interval=0.05)

    def offline():
        raise TimeoutError()

    env.factory = offline
    view = finish_exam(env, env.start())
    assert env.exams.pending_sessions() == [view["id"]]
    env.factory = lambda: env.model
    import time
    with TestClient(env.app):  # entering the context runs the app lifespan
        for _ in range(100):
            if not env.exams.pending_sessions():
                break
            time.sleep(0.05)
    assert env.exams.pending_sessions() == []
    assert {r.skill for r in env.progress.list_records("local")} >= {"writing", "speaking"}
