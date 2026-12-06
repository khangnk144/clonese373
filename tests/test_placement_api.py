"""UC-01 HTTP contract, happy path and finalize: real FastAPI app, fixture bank, scripted model."""

import pytest
from placement_api_support import ESSAY, build, forbidden_keys

from agent.placement import finalize_nodes
from agent.placement.result_models import PlacementResult
from agent.provider import ModelError
from evals.placement_fixtures import ScriptedPlacementModel, answer_for, fixture_bank
from evals.placement_simulator import item_keys, rid

BASE = "/api/placement/attempts"
SPEAKING = ["I live in a quiet street near the old market in my town.",
            "I study computer science and I also work part time in a cafe.",
            "At weekends I go hiking in the hills with a group of friends.",
            "Yes, I read every evening, mostly detective novels and comics.",
            "It relaxes me after work and it improves my English a lot."]


@pytest.fixture
def api(tmp_path):
    client, service = build(tmp_path)
    yield client, service
    service.store.close()


def walk(client, keys, writing=ESSAY, speaking=SPEAKING, correct=True):
    """Drive one attempt to `finalizing` over HTTP; returns every state response."""
    view = client.post(BASE, json={"request_id": rid()}).json()
    states, aid = [view], view["attempt_id"]
    while view["phase"] in ("reading", "listening"):
        item = view["current_item"]
        view = client.post(f"{BASE}/{aid}/answer", json={
            "request_id": rid(), "item_id": item["item_id"],
            **answer_for(keys[item["item_id"]], correct)}).json()
        states.append(view)
    states.append(client.post(f"{BASE}/{aid}/sections/writing/submit", json={
        "request_id": rid(), "confirmed": True, "text": writing}).json())
    for text in speaking:
        item = states[-1]["current_item"]
        states.append(client.post(f"{BASE}/{aid}/answer", json={
            "request_id": rid(), "item_id": item["item_id"], "text": text}).json())
    states.append(client.post(f"{BASE}/{aid}/sections/speaking/submit", json={
        "request_id": rid(), "confirmed": True}).json())
    return aid, states


def test_full_attempt_over_http_never_leaks_keys_and_finalizes(api):
    client, _ = api
    aid, states = walk(client, item_keys(fixture_bank()))
    assert all(not forbidden_keys(s) for s in states)
    first = states[0]
    assert first["current_item"]["stimulus"]["kind"] == "passage"
    listening = next(s for s in states if s["phase"] == "listening")
    assert listening["current_item"]["stimulus"]["text"] is None
    assert listening["current_item"]["stimulus"]["audio_url"].startswith("https://")
    writing = next(s for s in states if s["phase"] == "writing")
    assert writing["current_item"]["min_words"] == 100 and writing["awaiting_submit"] is True
    assert states[-2]["awaiting_submit"] is True and states[-2]["current_item"] is None
    assert states[-1]["phase"] == "finalizing"
    assert client.get(f"{BASE}/{aid}/result").json()["status"] == "processing"
    assert isinstance(client.get(f"{BASE}/{aid}/trace").json(), list)  # finalizing: readable
    done = client.post(f"{BASE}/{aid}/finalize")
    assert done.status_code == 200 and done.json()["status"] == "ready"
    assert client.get(f"{BASE}/{aid}/result").json() == done.json()
    assert [s["status"] for s in done.json()["steps"]] == ["done"] * 4
    rows = client.get(f"{BASE}/{aid}/trace").json()
    assert [r["timestamp"] for r in rows] == sorted(r["timestamp"] for r in rows)
    names = {r["event"] for r in rows}
    assert {"run_started", "cluster_decided", "human_input", "node_completed",
            "estimate_validated", "result_validated", "run_completed"} <= names
    text = str(rows)
    assert ESSAY[:30] not in text and all(s[:25] not in text for s in SPEAKING)
    assert client.delete(f"{BASE}/{aid}").status_code == 204
    assert client.get(f"{BASE}/{aid}").status_code == 404


def test_estimator_failure_keeps_answers_and_retry_succeeds(tmp_path):
    client, service = build(tmp_path, model=ScriptedPlacementModel(invalid_times=3))
    aid, _ = walk(client, item_keys(fixture_bank()))
    failed = client.post(f"{BASE}/{aid}/finalize")
    body = failed.json()
    assert failed.status_code == 502 and body["code"] == "estimator_failed"
    assert body["envelope"]["status"] == "error" and body["envelope"]["result"] is None
    assert body["envelope"]["error"]["code"] == "estimator_failed"
    assert {s["step"]: s["status"] for s in body["envelope"]["steps"]}["estimate_writing"] == \
        "failed"
    assert client.get(f"{BASE}/{aid}/result").json()["status"] == "error"
    assert client.get(f"{BASE}/{aid}").json()["counts"]["answered"] > 30  # answers intact
    retried = client.post(f"{BASE}/{aid}/finalize")  # the scripted model is valid again
    assert retried.status_code == 200 and retried.json()["status"] == "ready"
    service.store.close()


def test_model_error_and_missing_model_configuration(tmp_path):
    class Down(ScriptedPlacementModel):
        def complete(self, messages, trace, **kwargs):
            raise ModelError("Không gọi được model API.")

    client, service = build(tmp_path, model=Down())
    aid, _ = walk(client, item_keys(fixture_bank()))
    assert client.post(f"{BASE}/{aid}/finalize").json()["code"] == "model_error"

    def unconfigured():
        raise ValueError("Thiếu OPENAI_API_KEY trong .env của dự án.")

    service.model_factory = unconfigured
    response = client.post(f"{BASE}/{aid}/finalize")
    assert response.status_code == 503 and response.json()["code"] == "model_not_configured"
    service.store.close()


def test_invalid_assembled_result_is_reported_and_retryable(tmp_path, monkeypatch):
    client, service = build(tmp_path)
    aid, _ = walk(client, item_keys(fixture_bank()))
    real = finalize_nodes.build_envelope

    def broken(*args):
        PlacementResult.model_validate({})  # always raises a pydantic ValidationError

    monkeypatch.setattr(finalize_nodes, "build_envelope", broken)
    response = client.post(f"{BASE}/{aid}/finalize")
    assert response.status_code == 502 and response.json()["code"] == "result_invalid"
    monkeypatch.setattr(finalize_nodes, "build_envelope", real)
    assert client.post(f"{BASE}/{aid}/finalize").json()["status"] == "ready"
    service.store.close()


def test_speaking_left_empty_gives_an_incomplete_result(api):
    client, _ = api
    aid, _ = walk(client, item_keys(fixture_bank()), speaking=[])
    envelope = client.post(f"{BASE}/{aid}/finalize").json()
    speaking = envelope["result"]["skills"][3]
    assert envelope["status"] == "incomplete" and envelope["result"]["overall_estimate"] is None
    assert speaking == {**speaking, "band_estimate": None,
                        "band_range": [0.0, 9.0], "confidence": "low"}
    assert "speaking" not in envelope["result"]["recommended_focus"]
