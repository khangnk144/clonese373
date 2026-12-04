"""UC-02/03/06/07 gradebook hooks, band masking and UC-07 ownership over HTTP (auth ON).

Needs fastapi (and langgraph through the service doubles): skipped where they are missing."""

import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from auth_api_support import (  # noqa: E402
    Env,
    create_speaking,
    create_writing,
    seeded_auth_db,
)

from agent.progress.store import ProgressStore  # noqa: E402
from api.server import create_app  # noqa: E402
from evals import writing_essays as essays  # noqa: E402
from evals.panel_fixtures import ScriptedModerator, make_panel_service  # noqa: E402

BAND_KEYS = {"overall_band", "overall", "final_overall", "final_bands", "criteria_bands"}


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return seeded_auth_db(tmp_path_factory.mktemp("auth-template"))


@pytest.fixture
def env(tmp_path, template):
    return Env(tmp_path, template)


def band_values(value, path=""):
    """Every non-null value found under a band-carrying key, anywhere in a JSON-like value."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if (key in BAND_KEYS or (key == "criteria" and isinstance(item, dict))) \
                    and item not in (None, {}):
                found.append((f"{path}/{key}", item))
            elif key == "band" and item is not None and path.endswith("criteria"):
                found.append((f"{path}/{key}", item))
            found += band_values(item, f"{path}/{key}")
    elif isinstance(value, list):
        for item in value:
            found += band_values(item, path)
    return found


def post_writing(client, essay):
    return client.post("/api/writing/attempts",
                       json={"item_id": essays.T2_ITEM, "essay": essay})


# ---- UC-02 ------------------------------------------------------------------------------
def test_writing_completion_is_recorded_with_contract_fields(env):
    client = env.client("minhanh")
    attempt_id = create_writing(client)
    (record,) = env.progress.list_records("l-minhanh")
    assert (record.skill, record.uc, record.task, record.attempt_ref) == (
        "writing", "uc02", "task2", attempt_id)
    assert record.review_status == "not_required" and record.confidence == "medium"
    assert set(record.criteria) == {"task_response", "coherence_cohesion", "lexical_resource",
                                    "grammatical_range_accuracy"}
    shown = client.get(f"/api/writing/attempts/{attempt_id}").json()["assessment"]
    assert shown["overall_band"] == record.ai_band
    assert shown["band_review"]["band_source"] == "ai_estimate"
    assert client.get(f"/api/writing/attempts/{attempt_id}").status_code == 200
    assert len(env.progress.list_records("l-minhanh")) == 1  # a read records nothing


def test_pending_writing_band_never_reaches_the_learner(env):
    client = env.client("minhanh")
    response = post_writing(client, essays.INJECTION_T2)
    assert response.status_code == 201
    attempt = response.json()["attempt"]
    (record,) = env.progress.list_records("l-minhanh")
    assert record.review_status == "pending" and record.review_reason == "integrity_flag"
    attempt_id = attempt["attempt_id"]
    assert band_values(attempt) == []
    assert band_values(response.json()["events"]) == []
    assert attempt["assessment"]["band_review"]["label"] == "Đang chờ giáo viên duyệt"
    assert band_values(client.get(f"/api/writing/attempts/{attempt_id}").json()) == []
    assert band_values(client.get(f"/api/writing/attempts/{attempt_id}/trace").json()) == []
    # Once a teacher approves, the learner sees the band again, labelled.
    env.progress.apply_review(record.record_id, decision="approve", reviewer_id="t-ha")
    shown = client.get(f"/api/writing/attempts/{attempt_id}").json()["assessment"]
    assert shown["overall_band"] == record.ai_band
    assert shown["band_review"]["band_source"] == "teacher_approved"


def test_recording_failure_never_fails_the_request(env):
    class Broken:
        def __getattr__(self, name):
            raise RuntimeError("gradebook down")

    env.app.state.progress = Broken()
    client = env.client("minhanh")
    response = post_writing(client, essays.NORMAL_T2)
    assert response.status_code == 201
    run_id = response.json()["attempt"]["run_ids"][-1]
    rows = [json.loads(line) for line in
            (env.tmp_path / "traces" / f"{run_id}.jsonl").read_text().splitlines()]
    failed = [row for row in rows if row["event"] == "score_record_failed"]
    assert failed and failed[0]["error_type"] == "RuntimeError"
    assert essays.NORMAL_T2[:40] not in json.dumps(failed)


def test_lexis_candidates_owner_only_and_text_stays_out_of_traces(env):
    mine, other = env.client("minhanh"), env.client("quocbao")
    attempt_id = create_writing(mine)
    response = mine.get(f"/api/writing/attempts/{attempt_id}/lexis-candidates")
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert all(set(c) >= {"original", "suggestion", "reason", "context"} for c in candidates)
    denied = other.get(f"/api/writing/attempts/{attempt_id}/lexis-candidates")
    assert denied.status_code == 404
    assert "access_denied" in env.actions(actor_id="l-quocbao")
    assert env.client("co.ha").get(
        f"/api/writing/attempts/{attempt_id}/lexis-candidates").status_code == 403


# ---- UC-03 ------------------------------------------------------------------------------
def finish_speaking(client, words=60):
    session_id = create_speaking(client)
    text = " ".join(["because"] * words)
    last = None
    for _ in range(4):
        last = client.post(f"/api/sessions/{session_id}/answer", json={"text": text})
        assert last.status_code == 200, last.text
    return session_id, last.json()


def test_short_speaking_session_is_pending_and_masked(env):
    client = env.client("minhanh")
    session_id, body = finish_speaking(client, words=10)
    (record,) = env.progress.list_records("l-minhanh")
    assert (record.skill, record.uc, record.task) == ("speaking", "uc03", "part1")
    assert record.review_status == "pending" and record.criteria["pronunciation"] is None
    assert band_values(body["session"]) == [] and band_values(body["events"]) == []
    assert body["session"]["assessment"]["band_review"]["band_hidden"] is True
    assert band_values(client.get(f"/api/sessions/{session_id}").json()) == []
    assert band_values(client.get(f"/api/sessions/{session_id}/trace").json()) == []
    exported = json.loads(client.get(f"/api/sessions/{session_id}/export").text)
    assert band_values(exported["assessment"]) == []


def test_long_speaking_session_shows_band_with_label(env):
    client = env.client("quocbao")
    session_id, body = finish_speaking(client, words=60)
    (record,) = env.progress.list_records("l-quocbao")
    assert record.review_status == "not_required"
    assessment = client.get(f"/api/sessions/{session_id}").json()["assessment"]
    assert assessment["overall_band"] == record.ai_band
    assert assessment["band_review"]["band_source"] == "ai_estimate"


def test_speaking_lexis_candidates_owner_only(env):
    mine, other = env.client("minhanh"), env.client("quocbao")
    session_id, _ = finish_speaking(mine)
    assert mine.get(f"/api/sessions/{session_id}/lexis-candidates").status_code == 200
    assert other.get(f"/api/sessions/{session_id}/lexis-candidates").status_code == 404


# ---- UC-06 ------------------------------------------------------------------------------
def test_srs_review_counts_as_vocab_activity(env):
    client = env.client("minhanh")
    card = {"word": "ubiquitous", "meaning": "có mặt ở khắp nơi",
            "example": "Smartphones are ubiquitous in cities."}
    assert client.post("/api/srs/cards", json=card).status_code == 201
    question = client.get("/api/srs/review/next").json()["question"]
    answer = client.post("/api/srs/review", json={
        "card_id": question["card_id"], "kind": question["kind"], "answer": "ubiquitous"})
    assert answer.status_code == 200, answer.text
    activities = env.progress.activities("l-minhanh")
    assert [(a.kind, a.count) for a in activities] == [("vocab_review", 1)]


# ---- UC-07 ------------------------------------------------------------------------------
def panel_env(env, **kwargs):
    service = make_panel_service(env.tmp_path / "panel", **kwargs)
    app = create_app(
        lambda: env.speaking, env.speaking.store, env.tmp_path / "traces",
        allowed_hosts=["testserver"], srs_store=env.srs,
        writing_service_factory=lambda: env.writing, writing_store=env.writing.store,
        writing_index_path=env.writing.index.path, auth_store=env.auth, audit_log=env.audit,
        progress_store=env.progress, auth_required=True,
        exam_store_factory=lambda: env.exams,
        panel_service_factory=lambda: service, panel_store=service.store)
    env.app = app
    return service


def run_panel(client, **extra):
    return client.post("/api/panel/runs", json={
        "item_id": essays.T2_ITEM, "essay": essays.NORMAL_T2, **extra})


def test_panel_run_is_owned_recorded_and_visible_to_the_class_teacher(env):
    panel_env(env)
    mine = env.client("minhanh")
    response = run_panel(mine)
    assert response.status_code == 201
    run = response.json()["run"]
    run_id = run["run_id"]
    assert env.auth.owner_of("panel_run", run_id) == "l-minhanh"
    (record,) = env.progress.list_records("l-minhanh")
    assert (record.uc, record.skill, record.attempt_ref) == ("uc07", "writing", run_id)
    assert run["result"]["final_overall"] == record.ai_band
    # Not the owner: indistinguishable from a missing run, and audited.
    other = env.client("quocbao")
    assert other.get(f"/api/panel/runs/{run_id}").status_code == 404
    assert other.get(f"/api/panel/runs/{run_id}/trace").status_code == 404
    assert "access_denied" in env.actions(actor_id="l-quocbao")
    # Teacher of the learner's class: read-only; another class's teacher: refused.
    teacher = env.client("co.ha")
    assert teacher.get(f"/api/panel/runs/{run_id}").status_code == 200
    assert teacher.get(f"/api/panel/runs/{run_id}/trace").status_code == 200
    assert run_panel(teacher).status_code == 403
    assert env.client("co.lan").get(f"/api/panel/runs/{run_id}").status_code == 404
    assert "view_attempt" in env.actions(actor_id="t-ha")


def test_escalated_panel_run_is_pending_and_hidden_from_the_learner_only(env):
    panel_env(env, bands_a=(7, 7, 7, 7), bands_b=(5, 5, 5, 5),
              moderator=ScriptedModerator("escalate"))
    mine = env.client("minhanh")
    response = run_panel(mine)
    assert response.status_code == 201
    run_id = response.json()["run"]["run_id"]
    (record,) = env.progress.list_records("l-minhanh")
    assert record.review_status == "pending" and record.review_reason == "moderator_escalated"
    assert record.ai_band == 6.0  # provisional mean of the two examiners
    for body in (response.json(), mine.get(f"/api/panel/runs/{run_id}").json(),
                 mine.get(f"/api/panel/runs/{run_id}/trace").json()):
        assert band_values(body) == []
    shown = mine.get(f"/api/panel/runs/{run_id}").json()["result"]
    assert shown["band_review"]["label"] == "Đang chờ giáo viên duyệt"
    teacher_view = env.client("co.ha").get(f"/api/panel/runs/{run_id}").json()["result"]
    assert teacher_view["provisional"] is not None
    assert band_values(teacher_view)  # teachers see the provisional examiner bands


def test_panel_refuses_to_regrade_someone_elses_attempt(env):
    panel_env(env)
    attempt_id = create_writing(env.client("minhanh"))
    response = run_panel(env.client("quocbao"), from_attempt_id=attempt_id)
    assert response.status_code == 404
    assert "access_denied" in env.actions(actor_id="l-quocbao")
    assert env.client("minhanh").post(
        "/api/panel/runs", json={"from_attempt_id": attempt_id}).status_code == 201


def test_panel_refuses_to_regrade_an_attempt_held_for_teacher_review(env):
    """A panel re-grade of a held UC-02 attempt would show a band for the same essay early."""
    panel_env(env)
    mine = env.client("minhanh")
    attempt_id = post_writing(mine, essays.INJECTION_T2).json()["attempt"]["attempt_id"]
    (record,) = env.progress.list_records("l-minhanh")
    assert record.review_status == "pending"
    held = mine.post("/api/panel/runs", json={"from_attempt_id": attempt_id})
    assert held.status_code == 409
    assert band_values(held.json()) == []
    assert len(env.progress.list_records("l-minhanh")) == 1  # no panel run, no new record
    env.progress.apply_review(record.record_id, decision="approve", reviewer_id="t-ha")
    assert mine.post("/api/panel/runs", json={"from_attempt_id": attempt_id}).status_code == 201


# ---- no auth -----------------------------------------------------------------------------
def test_no_auth_run_without_injected_store_records_nothing(tmp_path):
    from writing_api_support import build, post  # noqa: PLC0415

    client, _ = build(tmp_path)
    assert post(client).status_code == 201
    assert client.app.state.progress_explicit is False
    assert object.__getattribute__(client.app.state.progress, "_target") is None  # never opened


def test_no_auth_with_injected_store_records_for_local(tmp_path):
    from writing_api_support import build  # noqa: PLC0415

    client, _ = build(tmp_path)
    store = ProgressStore(tmp_path / "progress.sqlite3")
    client.app.state.progress = store
    client.app.state.progress_explicit = True
    response = client.post("/api/writing/attempts",
                           json={"item_id": essays.T2_ITEM, "essay": essays.NORMAL_T2})
    assert response.status_code == 201
    assert len(store.list_records("local")) == 1
