import pytest

from agent.panel.service import PanelService
from api.panel_routes import ConfigError
from evals import writing_essays as essays
from evals.panel_fixtures import ScriptedModerator
from tests.panel_api_support import HIDDEN, build, post


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def test_consensus_run_roundtrip_and_trace(tmp_path):
    client, _ = build(tmp_path)
    response = post(client)
    assert response.status_code == 201
    run = response.json()["run"]
    assert run["status"] == "consensus" and HIDDEN.isdisjoint(run["bank_item"])
    result = run["result"]
    assert result["final_overall"] == 6.0 and result["moderator"] is None
    assert result["disclaimer"].startswith("Điểm ước lượng")
    assert [e["event"] for e in response.json()["events"]][0] == "panel_started"
    assert client.get(f"/api/panel/runs/{run['run_id']}").json()["run_id"] == run["run_id"]
    trace = client.get(f"/api/panel/runs/{run['run_id']}/trace").json()
    assert {"examiner_completed", "disagreement", "moderator_called", "panel_final"} <= {
        row["event"] for row in trace}
    assert "Students" not in str(trace) and essays.NORMAL_T2[:40] not in str(trace)


def test_moderated_and_escalated_runs(tmp_path):
    client, _ = build(tmp_path, bands_a=(7, 7, 7, 7), bands_b=(6, 6, 6, 6))
    result = post(client).json()["run"]["result"]
    assert result["status"] == "moderated" and result["moderator"]["citations"]
    client, _ = build(tmp_path / "esc", bands_a=(7, 7, 7, 7), bands_b=(5, 5, 5, 5),
                      moderator=ScriptedModerator("escalate"))
    result = post(client).json()["run"]["result"]
    assert result["status"] == "escalated_to_teacher" and result["final_overall"] is None
    assert result["provisional"]["label"] and result["needs_teacher_review"]


def test_from_attempt_id_reuses_item_and_essay(tmp_path):
    from evals.writing_fixtures import ScriptedWritingModel, make_writing_service

    writing, _ = make_writing_service(tmp_path / "w", ScriptedWritingModel())
    attempt = writing.assess(essays.T2_ITEM, essays.NORMAL_T2)
    client, _ = build(tmp_path / "p", writing_store=writing.store)
    response = client.post("/api/panel/runs", json={"from_attempt_id": attempt.attempt_id})
    assert response.status_code == 201
    run = response.json()["run"]
    assert run["from_attempt_id"] == attempt.attempt_id and run["essay"] == attempt.essay
    assert run["item_id"] == essays.T2_ITEM
    clash = client.post("/api/panel/runs", json={
        "from_attempt_id": attempt.attempt_id, "item_id": essays.T1_ITEM})
    assert clash.status_code == 400


def test_bad_requests(tmp_path):
    client, _ = build(tmp_path)
    assert post(client, essay="  ").status_code == 400
    assert post(client, item="nope").status_code == 400
    assert client.post("/api/panel/runs", json={"item_id": essays.T2_ITEM}).status_code == 400
    assert post(client, from_attempt_id="f" * 32).status_code == 404
    assert client.get("/api/panel/runs/" + "0" * 32).status_code == 404
    assert client.get("/api/panel/runs/not-hex").status_code == 404
    assert client.get("/api/panel/runs/" + "0" * 32 + "/trace").status_code == 404


def test_missing_config_is_503_and_missing_index_is_400(tmp_path):
    def broken():
        raise ConfigError("Thiếu OPENAI_API_KEY trong .env của dự án.")

    client, _ = build(tmp_path, factory=broken)
    assert post(client).status_code == 503
    service = build(tmp_path / "x")[1]
    service.index.ensure_compatible = lambda *a: (_ for _ in ()).throw(
        RuntimeError("Chưa dựng chỉ mục: chạy scripts/bootstrap_writing_descriptors.py"))
    client, _ = build(tmp_path / "y", factory=lambda: service)
    assert post(client).status_code == 400


def test_model_failure_is_502_with_the_saved_run(tmp_path):
    class Down:
        def complete(self, messages, trace):
            raise RuntimeError("Synthetic timeout")

    service = build(tmp_path / "a")[1]
    service.model_factories["B"] = lambda: Down()
    client, _ = build(tmp_path / "b", factory=lambda: service)
    response = post(client)
    assert response.status_code == 502
    body = response.json()
    assert body["run"]["status"] == "failed" and "Synthetic timeout" in body["detail"]
    assert client.get(f"/api/panel/runs/{body['run']['run_id']}").json()["status"] == "failed"
    assert isinstance(service, PanelService)
