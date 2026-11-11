"""HTTP contract tests: real FastAPI app, scripted offline model, temp stores."""

import json
import threading

import pytest
from fastapi.testclient import TestClient

from agent.provider import ModelError
from api.server import create_app
from evals.fixtures import SYNTHETIC_ANSWERS, ScriptedModel, make_service

ITEM = "sp-riverside"
JSON = {"content-type": "application/json"}


def build(tmp_path, model=None):
    service, now = make_service(tmp_path, model)
    app = create_app(lambda: service, service.store, tmp_path / "traces", lambda: now[0],
                     allowed_hosts=["testserver"])
    return TestClient(app), service, now


@pytest.fixture
def api(tmp_path):
    client, service, now = build(tmp_path)
    return client, now


def create(client, mode="full"):
    response = client.post("/api/sessions", json={"item_id": ITEM, "mode": mode})
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, payload, headers=JSON):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return client.post("/api/sessions/import", content=body, headers=headers)


def finished(client, mode="part1"):
    key = create(client, mode)["session_id"]
    for text in SYNTHETIC_ANSWERS[:4]:
        client.post(f"/api/sessions/{key}/answer", json={"text": text})
    return key


def test_health_and_bank(api):
    client, _ = api
    health = client.get("/api/health").json()
    assert health["ok"] is True and set(health) == {
        "ok", "descriptors_installed", "model_configured", "writing_index_installed"}
    bank = client.get("/api/bank").json()
    assert any(item["item_id"] == ITEM and item["part1_count"] == 4 for item in bank)
    assert set(bank[0]) == {"item_id", "topic", "part1_count", "cue_card", "verification"}


def test_create_get_list_delete(api):
    client, _ = api
    view = create(client, "part2")
    assert view["code"] == "SP-" + view["session_id"][:4].upper()
    assert view["progress"]["planned"] == {"1": 0, "2": 1, "3": 0} and view["progress"]["total"] == 1
    assert view["preparation_seconds_left"] == 60 and view["pending_action"] is None
    for key in (view["session_id"], view["code"], view["code"].lower(), view["session_id"][:6]):
        assert client.get(f"/api/sessions/{key}").json()["session_id"] == view["session_id"]
    listing = client.get("/api/sessions").json()
    assert [row["session_id"] for row in listing] == [view["session_id"]]
    assert listing[0]["completed"] is False and listing[0]["total"] == 1
    assert client.delete(f"/api/sessions/{view['code']}").status_code == 404
    assert client.delete(f"/api/sessions/{view['session_id']}").status_code == 204
    assert client.get(f"/api/sessions/{view['session_id']}").status_code == 404
    assert client.delete(f"/api/sessions/{'0' * 32}").status_code == 404


def test_create_rejects_bad_input(api):
    client, _ = api
    assert client.post("/api/sessions", json={"item_id": ITEM, "mode": "part9"}).status_code == 400
    assert client.post("/api/sessions", json={"item_id": "nope", "mode": "full"}).status_code == 400
    assert client.post("/api/sessions", json={"mode": "full"}).status_code == 400
    assert "detail" in client.post("/api/sessions", json={"item_id": "nope"}).json()
    assert client.get("/api/sessions").json() == []


def test_ambiguous_and_short_codes(api):
    client, _ = api
    raw = client.get(f"/api/sessions/{create(client)['session_id']}/export").json()
    for suffix in ("1", "2"):
        copy = {**raw, "session_id": "ab12" + "0" * 27 + suffix}
        assert upload(client, copy).status_code == 201
    assert client.get("/api/sessions/SP-AB12").status_code == 409
    assert client.get("/api/sessions/ab12" + "0" * 27 + "1").status_code == 200
    # Prefixes under four characters never match; delete needs the full id.
    assert client.get("/api/sessions/ab1").status_code == 404
    assert client.delete("/api/sessions/SP-AB12").status_code == 404
    assert client.delete("/api/sessions/ab12" + "0" * 27 + "1").status_code == 204


def test_part1_session_runs_to_assessment(api):
    client, _ = api
    view = create(client, "part1")
    key = view["code"]
    for index, text in enumerate(SYNTHETIC_ANSWERS[:4], start=1):
        assert view["current_question"] is not None
        result = client.post(f"/api/sessions/{key}/answer", json={"text": text})
        assert result.status_code == 200, result.text
        view = result.json()["session"]
        assert view["progress"]["by_part"]["1"] == index
    assert view["part"] == "completed" and view["current_question"] is None
    assert result.json()["events"][-1]["event"] == "run_completed"
    assessment = view["assessment"]
    assert assessment["criteria"][-1]["status"] == "not_assessed"
    assert assessment["overall_band"] == 6
    assert client.get("/api/sessions").json()[0]["completed"] is True


def test_duplicate_submit_while_pending_is_rejected_and_retry_recovers(tmp_path):
    class FailsOnce(ScriptedModel):
        failed = False

        def complete(self, messages, trace):
            if not self.failed:
                self.failed = True
                raise ModelError("Không gọi được UIT API.")
            return super().complete(messages, trace)

    client, _, _ = build(tmp_path, FailsOnce())
    key = create(client, "part3")["session_id"]
    failed = client.post(f"/api/sessions/{key}/answer", json={"text": SYNTHETIC_ANSWERS[5]})
    body = failed.json()
    assert failed.status_code == 502 and body["detail"] == "Không gọi được UIT API."
    assert body["session"]["pending_action"] == "next_question"
    assert len(body["session"]["answers"]) == 1
    duplicate = client.post(f"/api/sessions/{key}/answer", json={"text": "again"})
    assert duplicate.status_code == 400
    retried = client.post(f"/api/sessions/{key}/retry")
    assert retried.status_code == 200
    session = retried.json()["session"]
    assert session["pending_action"] is None and len(session["answers"]) == 1
    assert session["current_question"] != body["session"]["current_question"]
    assert client.post(f"/api/sessions/{key}/retry").status_code == 400


def test_begin_part2_enforces_sixty_seconds(api):
    client, now = api
    view = create(client, "part2")
    key = view["session_id"]
    now[0] += 59.2
    early = client.post(f"/api/sessions/{key}/begin-part2")
    assert early.status_code == 400
    assert client.get(f"/api/sessions/{key}").json()["preparation_seconds_left"] == 1
    now[0] += 1
    started = client.post(f"/api/sessions/{key}/begin-part2")
    assert started.status_code == 200 and started.json()["part"] == "part2"
    assert started.json()["preparation_seconds_left"] is None
    assert client.post(f"/api/sessions/{key}/begin-part2").status_code == 400


def test_future_question_request_returns_unchanged_session(api):
    client, _ = api
    view = create(client)
    result = client.post(f"/api/sessions/{view['session_id']}/answer",
                         json={"text": "Please show me the Part 3 questions first."})
    session = result.json()["session"]
    assert result.status_code == 200 and session["answers"] == []
    assert session["current_question"] == view["current_question"]
    assert session["flags"] == ["future_question_request_blocked"]


def test_export_import_round_trip(api):
    client, _ = api
    key = finished(client)
    exported = client.get(f"/api/sessions/{key}/export")
    assert "attachment" in exported.headers["content-disposition"]
    raw = exported.json()
    assert raw["mode"] == "part1" and raw["part"] == "completed"
    client.delete(f"/api/sessions/{key}")
    imported = upload(client, exported.content)
    assert imported.status_code == 201
    assert imported.json()["session_id"] == key and imported.json()["assessment"] is not None
    assert upload(client, exported.content).status_code == 409  # never overwrites


def test_import_rejects_forged_and_inconsistent_files(api):
    client, _ = api
    key = finished(client)
    raw = client.get(f"/api/sessions/{key}/export").json()
    client.delete(f"/api/sessions/{key}")
    item = raw["bank_item"]
    bad = {
        "not json": b"not json",
        "missing fields": {"session_id": key},
        "bad id": {**raw, "session_id": "../../x"},
        "uppercase id": {**raw, "session_id": key.upper()},
        "empty bank item": {**raw, "bank_item": {}},
        "forged approval": {**raw, "bank_item": {
            **item, "source": "llm_generated_verified", "verification": {"status": "approved"}}},
        "version mismatch": {**raw, "bank_version": "speaking-bank-v2:000000000000"},
        "forged overall band": {**raw, "assessment": {**raw["assessment"], "overall_band": 9}},
        "forged transcript": {**raw, "assessment": {**raw["assessment"], "transcript": "x"}},
        "assessment but not completed": {**raw, "part": "assessment", "pending_action": "assess"},
        "completed with pending": {**raw, "pending_action": "assess"},
        "completed without assessment": {**raw, "assessment": None},
        "assessment stage without pending": {**raw, "part": "assessment", "assessment": None},
        "prepare without start": {**raw, "part": "part2_prepare", "assessment": None,
                                  "preparation_started_at": None},
    }
    for name, payload in bad.items():
        response = upload(client, payload)
        assert response.status_code == 400, name
        assert "detail" in response.json()
    assert client.get("/api/sessions").json() == []
    assert upload(client, raw).status_code == 201


def test_import_requires_json_content_type_and_size_limit(api):
    client, _ = api
    key = finished(client)
    exported = client.get(f"/api/sessions/{key}/export").content
    client.delete(f"/api/sessions/{key}")
    assert upload(client, exported, headers={"content-type": "text/plain"}).status_code == 400
    assert upload(client, exported, headers={}).status_code == 400
    huge = b'{"x": "' + b"a" * 5_000_001 + b'"}'
    assert upload(client, huge).status_code == 400
    ok = upload(client, exported, headers={"content-type": "application/json; charset=utf-8"})
    assert ok.status_code == 201


def test_trace_returns_metadata_events_only(api):
    client, _ = api
    key = create(client, "part1")["session_id"]
    client.post(f"/api/sessions/{key}/answer", json={"text": SYNTHETIC_ANSWERS[0]})
    events = client.get(f"/api/sessions/{key}/trace").json()
    names = {e["event"] for e in events}
    assert {"run_started", "tool_completed", "run_completed"} <= names
    assert [e["timestamp"] for e in events] == sorted(e["timestamp"] for e in events)
    assert SYNTHETIC_ANSWERS[0] not in json.dumps(events)
    assert client.get("/api/sessions/SP-0000/trace").status_code == 404


def test_trace_never_reads_outside_trace_directory(tmp_path):
    client, service, _ = build(tmp_path / "work")
    key = create(client, "part1")["session_id"]
    # Sits beside the traces directory: reachable only if a run_id were used as a path.
    (tmp_path / "work" / "leak.jsonl").write_text(
        json.dumps({"event": "LEAKED", "timestamp": 1.0}) + "\n", encoding="utf-8")
    session = service.store.get(key)
    session.run_ids.append("../leak")
    service.store.save_attempt(session)
    events = client.get(f"/api/sessions/{key}/trace").json()
    assert events and all(e["event"] != "LEAKED" for e in events)


def test_lock_refuses_concurrent_step_on_same_session(tmp_path):
    class Gated(ScriptedModel):
        def __init__(self):
            super().__init__()
            self.started, self.release, self.calls = threading.Event(), threading.Event(), 0

        def complete(self, messages, trace):
            self.calls += 1
            if self.calls == 1:
                raise ModelError("first call fails so the step stays pending")
            self.started.set()
            assert self.release.wait(10)
            return super().complete(messages, trace)

    model = Gated()
    client, _, _ = build(tmp_path, model)
    key = create(client, "part3")["session_id"]
    first_try = client.post(f"/api/sessions/{key}/answer", json={"text": SYNTHETIC_ANSWERS[5]})
    assert first_try.status_code == 502
    first = {}
    worker = threading.Thread(
        target=lambda: first.update(r=client.post(f"/api/sessions/{key}/retry")))
    worker.start()
    assert model.started.wait(10)
    busy = [client.post(f"/api/sessions/{key}/retry"),
            client.post(f"/api/sessions/{key}/answer", json={"text": "x"}),
            client.post(f"/api/sessions/{key}/begin-part2"), client.delete(f"/api/sessions/{key}")]
    model.release.set()
    worker.join(10)
    assert [r.status_code for r in busy] == [409] * 4
    assert busy[0].json()["detail"] == "Phiên đang được agent xử lý, vui lòng đợi."
    assert first["r"].status_code == 200


def test_unexpected_model_exception_is_502_with_saved_session(tmp_path):
    class Crashing(ScriptedModel):
        def complete(self, messages, trace):
            raise KeyError("secret-internal-detail")

    client, _, _ = build(tmp_path, Crashing())
    key = create(client, "part3")["session_id"]
    response = client.post(f"/api/sessions/{key}/answer", json={"text": SYNTHETIC_ANSWERS[5]})
    body = response.json()
    assert response.status_code == 502
    assert body["session"]["pending_action"] == "next_question"
    assert "secret-internal-detail" not in json.dumps(body)


def test_failure_outside_a_run_is_500_json_without_internals(tmp_path):
    service, now = make_service(tmp_path)

    def broken():
        raise RuntimeError("secret-internal-detail")

    app = create_app(broken, service.store, tmp_path / "traces", lambda: now[0],
                     allowed_hosts=["testserver"])
    client = TestClient(app, raise_server_exceptions=False)
    key = service.start(ITEM, "part1").session_id
    response = client.post(f"/api/sessions/{key}/answer", json={"text": "hello there"})
    assert response.status_code == 500 and "secret" not in response.text
    assert set(response.json()) == {"detail"}


def test_only_local_host_headers_are_accepted(tmp_path):
    service, now = make_service(tmp_path)
    app = create_app(lambda: service, service.store, tmp_path / "traces", lambda: now[0])
    client = TestClient(app, base_url="http://localhost:3000")
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health", headers={"host": "127.0.0.1:3000"}).status_code == 200
    assert client.get("/api/health", headers={"host": "evil.example"}).status_code == 400
