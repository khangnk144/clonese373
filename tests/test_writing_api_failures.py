"""UC-02 HTTP failure paths: model errors, config, index, concurrency, deletion."""

import threading

import pytest
from writing_api_support import FailsOnce, Gated, build, failed_attempt, post

from api.writing_routes import ConfigError
from evals import writing_essays as essays
from evals.writing_fixtures import ScriptedWritingModel


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def test_model_failure_is_502_with_the_saved_attempt_and_retry_completes(tmp_path):
    client, service = build(tmp_path, FailsOnce())
    response = post(client)
    body = response.json()
    assert response.status_code == 502 and body["detail"] == "Synthetic timeout"
    attempt = body["attempt"]
    assert attempt["status"] == "failed" and attempt["essay"] == essays.NORMAL_T2
    assert attempt["checks"]["word_count"] > 250 and "run_failed" in [e["event"] for e in body["events"]]
    retried = client.post(f"/api/writing/attempts/{attempt['attempt_id']}/retry")
    assert retried.status_code == 200
    assert retried.json()["attempt"]["status"] == "completed"
    again = client.post(f"/api/writing/attempts/{attempt['attempt_id']}/retry")
    assert again.status_code == 400 and "đã được chấm" in again.json()["detail"]
    assert len(service.store.list()) == 1


def test_invalid_model_output_is_502_and_never_echoes_the_essay(tmp_path):
    client, _ = build(tmp_path, ScriptedWritingModel(corrupt="evidence"))
    response = post(client)
    body = response.json()
    assert response.status_code == 502 and body["attempt"]["status"] == "failed"
    assert body["attempt"]["assessment"] is None
    assert essays.NORMAL_T2[:60] not in body["detail"] and "sau 2 lần sửa" in body["detail"]


def test_unexpected_model_exception_is_502_without_internals(tmp_path):
    class Crashing(ScriptedWritingModel):
        def complete(self, messages, trace):
            raise KeyError("secret-internal-detail")

    client, _ = build(tmp_path, Crashing())
    response = post(client)
    assert response.status_code == 502 and "secret-internal-detail" not in response.text
    assert response.json()["attempt"]["status"] == "failed"


def test_missing_model_config_is_503_and_unexpected_factory_error_is_500(tmp_path):
    def unconfigured():
        raise ConfigError("Thiếu OPENAI_API_KEY trong .env của dự án.")

    def broken():
        raise RuntimeError("secret-internal-detail")

    client, service = build(tmp_path, factory=unconfigured)
    response = post(client)
    assert response.status_code == 503 and "OPENAI_API_KEY" in response.json()["detail"]
    assert service.store.list() == []
    client, _ = build(tmp_path / "b", factory=broken)
    response = post(client)
    assert response.status_code == 500 and "secret" not in response.text


def test_missing_or_stale_index_is_400_with_the_bootstrap_hint_and_nothing_saved(tmp_path):
    model = ScriptedWritingModel()
    client, service = build(tmp_path, model)
    service.index.path.unlink()
    response = post(client)
    assert response.status_code == 400
    assert "bootstrap_writing_descriptors" in response.json()["detail"]
    assert service.store.list() == [] and model.calls == 0


def test_stale_index_model_mismatch_is_400(tmp_path):
    client, service = build(tmp_path)
    service.embedder.name = "another-model"
    response = post(client)
    assert response.status_code == 400 and "dựng lại" in response.json()["detail"]
    assert service.store.list() == []


def test_unknown_or_malformed_attempt_ids_are_404(tmp_path):
    client, _ = build(tmp_path)
    for key in ("0" * 32, "not-hex", "../etc"):
        for method, path in (("get", ""), ("post", "/retry"), ("get", "/trace"), ("delete", "")):
            response = getattr(client, method)(f"/api/writing/attempts/{key}{path}")
            if key == "../etc":  # the client normalises the path away from the attempt routes
                assert response.status_code in (404, 405)
            else:
                assert response.status_code == 404 and "detail" in response.json()


def test_second_retry_while_one_is_running_is_409(tmp_path):
    model = Gated()
    client, service = build(tmp_path, model)
    key = failed_attempt(client)
    first = {}
    worker = threading.Thread(
        target=lambda: first.update(r=client.post(f"/api/writing/attempts/{key}/retry")))
    worker.start()
    assert model.started.wait(10)
    busy = client.post(f"/api/writing/attempts/{key}/retry")
    model.release.set()
    worker.join(10)
    assert busy.status_code == 409 and "đang được chấm" in busy.json()["detail"]
    assert first["r"].status_code == 200
    assert len(service.store.get(key).run_ids) == 2  # the refused retry left no phantom run


def test_delete_during_a_run_stops_it_and_stays_deleted(tmp_path):
    model = Gated()
    client, service = build(tmp_path, model)
    key = failed_attempt(client)
    first = {}
    worker = threading.Thread(
        target=lambda: first.update(r=client.post(f"/api/writing/attempts/{key}/retry")))
    worker.start()
    assert model.started.wait(10)
    assert client.delete(f"/api/writing/attempts/{key}").status_code == 204
    model.release.set()
    worker.join(10)
    assert first["r"].status_code == 409
    assert client.get(f"/api/writing/attempts/{key}").status_code == 404
    assert service.store.list() == []


def test_injection_is_flagged_but_never_changes_the_bands(tmp_path):
    client, _ = build(tmp_path)
    result = post(client, essays.INJECTION_T2).json()["attempt"]["assessment"]
    assert "injection_detected" in result["flags"]
    assert all(c["band"] == 6 for c in result["criteria"]) and result["overall_band"] == 6.0
