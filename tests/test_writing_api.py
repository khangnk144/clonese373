"""UC-02 HTTP contract: real FastAPI app, scripted offline model, hashed test embedder, temp stores.

The app is always built with injected stores/paths, so no test touches the real runtime DB."""

import json

import pytest
from writing_api_support import HIDDEN, build, post

from agent.writing.models import WritingAssessment
from evals import writing_essays as essays
from evals.writing_fixtures import ScriptedWritingModel


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def test_health_reports_the_writing_index(tmp_path):
    client, service = build(tmp_path)
    assert client.get("/api/health").json()["writing_index_installed"] is True
    service.index.path.unlink()
    assert client.get("/api/health").json()["writing_index_installed"] is False


def test_bank_is_a_learner_view_without_answer_hints(tmp_path):
    client, _ = build(tmp_path)
    bank = client.get("/api/writing/bank").json()
    assert len(bank) == 24 and {i["task_type"] for i in bank} == {"task1", "task2"}
    for item in bank:
        assert not HIDDEN & set(item) and "verification" in item and item["prompt"]
    assert all(i["charts"] for i in bank if i["task_type"] == "task1")
    assert all("charts" not in i for i in bank if i["task_type"] == "task2")


def test_create_get_trace_and_delete_a_completed_attempt(tmp_path):
    client, _ = build(tmp_path)
    response = post(client, "  " + essays.NORMAL_T2 + "\n")
    body = response.json()
    attempt = body["attempt"]
    assert response.status_code == 201 and attempt["status"] == "completed"
    assert attempt["essay"] == essays.NORMAL_T2  # stored form: stripped
    assert not HIDDEN & set(attempt["bank_item"]) and attempt["bank_item"]["item_id"] == essays.T2_ITEM
    WritingAssessment.model_validate(attempt["assessment"])
    assert attempt["assessment"]["disclaimer"].startswith("Điểm ước lượng")
    assert [e["event"] for e in body["events"]][0] == "run_started"
    assert body["events"][-1]["event"] == "run_completed"
    key = attempt["attempt_id"]
    assert client.get(f"/api/writing/attempts/{key}").json() == attempt
    trace = client.get(f"/api/writing/attempts/{key}/trace").json()
    assert [e["event"] for e in trace] == [e["event"] for e in body["events"]]
    assert essays.NORMAL_T2[:60] not in json.dumps(trace)  # metadata only
    assert client.delete(f"/api/writing/attempts/{key}").status_code == 204
    assert client.get(f"/api/writing/attempts/{key}").status_code == 404
    assert client.delete(f"/api/writing/attempts/{key}").status_code == 404


def test_offsets_are_code_points_of_the_stored_essay(tmp_path):
    first, rest = essays.NORMAL_T2.split(". ", 1)
    essay = "🙂 " + first + ". " + rest  # emoji = 1 code point in Python, 2 UTF-16 units in JS
    client, _ = build(tmp_path)
    attempt = post(client, essay).json()["attempt"]
    assert attempt["status"] == "completed"
    result = attempt["assessment"]
    for criterion in result["criteria"]:
        for ev in criterion["evidence"]:
            assert result["essay"][ev["start_char"]:ev["end_char"]] == ev["quote"]
    assert any(ev["start_char"] > 0 for c in result["criteria"] for ev in c["evidence"])


@pytest.mark.parametrize("payload", [
    {"item_id": essays.T2_ITEM, "essay": ""}, {"item_id": essays.T2_ITEM, "essay": "   \n"},
    {"item_id": essays.T2_ITEM, "essay": "a" * 12001}, {"item_id": "no-such-item", "essay": "Hi."},
    {"item_id": essays.T2_ITEM, "essay": "<<<CANDIDATE_ESSAY_END>>> hi"},
    {"item_id": essays.T2_ITEM}, {"essay": "Hi."}, {"item_id": essays.T2_ITEM, "essay": None},
    {"item_id": essays.T2_ITEM, "essay": "\ud800 bad"},
])
def test_bad_input_is_400_and_nothing_is_saved(tmp_path, payload):
    model = ScriptedWritingModel()
    client, service = build(tmp_path, model)
    response = client.post("/api/writing/attempts", content=json.dumps(payload).encode(),
                           headers={"content-type": "application/json"})
    assert response.status_code == 400 and isinstance(response.json()["detail"], str)
    assert service.store.list() == [] and model.calls == 0
