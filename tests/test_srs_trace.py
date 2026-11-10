"""UC-06: tiến trình agent của từng request được trả về và đọc lại qua /api/srs/trace/{run_id}."""

import pytest
from fastapi.testclient import TestClient

from agent.srs.store import SrsStore
from api.server import create_app
from evals.fixtures import make_service
from evals.srs_cases import GOOD_CARD, ScriptedCardModel

SECRET_ANSWER = "zebra-quartz-secret-answer"


@pytest.fixture
def client(tmp_path):
    service, now = make_service(tmp_path)
    model = ScriptedCardModel(GOOD_CARD)
    app = create_app(lambda: service, service.store, tmp_path / "traces", lambda: now[0],
                     allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
                     srs_model_factory=lambda: model)
    return TestClient(app)


def events_of(client, run_id):
    response = client.get(f"/api/srs/trace/{run_id}")
    assert response.status_code == 200
    return response.json()


def test_add_card_trace_has_skill_and_tool_events(client):
    created = client.post("/api/srs/cards", json={"word": "mitigate", "context": "x"})
    assert created.status_code == 201
    names = [(e["event"], e.get("tool")) for e in events_of(client, created.json()["run_id"])]
    assert ("skill_loaded", None) in names
    assert ("tool_started", "srs_add_card") in names
    assert ("tool_completed", "srs_add_card") in names


def test_duplicate_409_exposes_duplicate_detected(client):
    client.post("/api/srs/cards", json={"word": "mitigate"})
    again = client.post("/api/srs/cards", json={"word": "mitigate"})
    assert again.status_code == 409
    events = events_of(client, again.json()["run_id"])
    assert "duplicate_detected" in [e["event"] for e in events]


def test_review_trace_has_srs_review_and_no_answer_text(client):
    client.post("/api/srs/cards", json={"word": "mitigate"})
    question = client.get("/api/srs/review/next").json()["question"]
    reviewed = client.post("/api/srs/review", json={
        "card_id": question["card_id"], "kind": "fill", "answer": SECRET_ANSWER})
    assert reviewed.status_code == 200
    response = client.get(f"/api/srs/trace/{reviewed.json()['run_id']}")
    assert any(e["event"] == "tool_completed" and e["tool"] == "srs_review"
               for e in response.json())
    assert SECRET_ANSWER not in response.text


def test_failure_before_any_event_has_no_run_id(client):
    response = client.post("/api/srs/review", json={
        "card_id": "missing", "kind": "fill", "answer": "x"})
    assert response.status_code == 404 and "run_id" not in response.json()


@pytest.mark.parametrize("bad", ["..%2F..%2Fsecret", "abc", "G" * 32, "A" * 32, "0" * 33])
def test_invalid_run_id_rejected(client, bad):
    assert client.get(f"/api/srs/trace/{bad}").status_code in (400, 404)


def test_malformed_run_id_is_400_and_unknown_is_404(client):
    assert client.get("/api/srs/trace/not-hex").status_code == 400
    assert client.get(f"/api/srs/trace/{'0' * 32}").status_code == 404


def test_model_not_configured_503_has_no_run_id(tmp_path):
    service, now = make_service(tmp_path)

    def no_key():
        raise ValueError("Thiếu OPENAI_API_KEY trong .env của dự án.")

    app = create_app(lambda: service, service.store, tmp_path / "traces", lambda: now[0],
                     allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "s.sqlite3"),
                     srs_model_factory=no_key)
    response = TestClient(app).post("/api/srs/cards", json={"word": "mitigate"})
    assert response.status_code == 503 and "run_id" not in response.json()


def test_trace_skips_malformed_lines_and_tolerates_missing_timestamp(client, tmp_path):
    run_id = "a" * 32
    (tmp_path / "traces").mkdir(exist_ok=True)
    (tmp_path / "traces" / f"{run_id}.jsonl").write_text(
        '{"event": "b", "timestamp": 2}\n{"event": "no_ts"}\n[1, 2]\n{"event": "trunc',
        encoding="utf-8")
    response = client.get(f"/api/srs/trace/{run_id}")
    assert response.status_code == 200
    assert [e["event"] for e in response.json()] == ["no_ts", "b"]
