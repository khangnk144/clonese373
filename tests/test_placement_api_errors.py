"""UC-01 HTTP error codes: every contract status/code, bank errors, busy, ownership."""

import pytest
from placement_api_support import build

from agent.placement.claims import claim
from agent.placement.service import PlacementService
from agent.placement.storage import PlacementStore
from evals.placement_fixtures import fixture_bank, untagged_fixture_bank
from evals.placement_simulator import rid

BASE = "/api/placement/attempts"


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


@pytest.fixture
def api(tmp_path):
    client, service = build(tmp_path)
    yield client, service
    service.store.close()


def started(client):
    response = client.post(BASE, json={"request_id": rid()})
    assert response.status_code == 201
    return response.json()


def post(client, path, **body):
    return client.post(f"{BASE}/{path}", json={"request_id": rid(), **body})


def code(response):
    return response.status_code, response.json().get("code")


def test_bank_errors_are_structured_503(tmp_path):
    client, service = build(tmp_path, bank=untagged_fixture_bank())
    response = client.post(BASE, json={"request_id": rid()})
    body = response.json()
    assert response.status_code == 503 and body["code"] == "placement_bank_insufficient"
    assert len(body["missing"]) == 6 and body["untagged"] == {"reading": 35, "listening": 35}
    assert body["requirements"]["cluster_size"] == 5 and body["invalid"] == []
    service.store.close()
    bad = fixture_bank()
    bad["reading"][0]["questions"][0]["difficulty"] = "hard"
    client, service = build(tmp_path / "b", bank=bad)
    body = client.post(BASE, json={"request_id": rid()}).json()
    assert body["code"] == "placement_bank_invalid" and body["invalid"][0]["reason"]
    service.store.close()


def test_real_bank_without_difficulty_tags_refuses_to_start(tmp_path):
    service = PlacementService(PlacementStore(tmp_path / "p.sqlite3"), trace_dir=tmp_path / "t")
    client, _ = build(tmp_path, service=service)
    raw = service.bank_loader()  # the default loader: the real data/bank files
    tagged = any(q.get("difficulty") or s.get("difficulty") for k in ("reading", "listening")
                 for s in raw[k] for q in s["questions"])
    response = client.post(BASE, json={"request_id": rid()})
    if not tagged:  # today's bank: the expected, structured refusal
        assert code(response) == (503, "placement_bank_insufficient")
        assert len(response.json()["missing"]) == 6
    else:  # once the team tags data/bank: a clean start or a structured bank report
        assert response.status_code in (201, 503)
    service.store.close()


def test_start_conflicts_and_busy(api):
    client, service = api
    view = started(client)
    assert code(client.post(BASE, json={"request_id": rid()})) == (409, "active_attempt_exists")
    with claim(service.store.path, view["attempt_id"]):
        assert code(post(client, f"{view['attempt_id']}/answer", item_id="x", choice=0)) == \
            (409, "attempt_busy")
        assert code(client.delete(f"{BASE}/{view['attempt_id']}")) == (409, "attempt_busy")
    with claim(service.store.path, "learner:local"):
        assert code(client.post(BASE, json={"request_id": rid()})) == (409, "attempt_busy")


def test_not_found_and_ownership(api):
    client, _ = api
    view = started(client)
    aid = view["attempt_id"]
    assert code(client.get(f"{BASE}/not-a-hex-id")) == (404, "attempt_not_found")
    assert code(client.get(f"{BASE}/{'f' * 32}")) == (404, "attempt_not_found")
    assert code(client.get(f"{BASE}/{aid}?learner_id=someone_else")) == (404, "attempt_not_found")
    assert code(client.post(f"{BASE}/{aid}/finalize?learner_id=x")) == (404, "attempt_not_found")
    assert client.get(f"{BASE}/{aid}").json()["last_event"] is None
    assert client.get(f"{BASE}/{aid}?learner_id=bad!").status_code == 400


def test_answer_error_codes(api):
    client, _ = api
    view = started(client)
    aid, item = view["attempt_id"], view["current_item"]["item_id"]
    assert code(post(client, f"{aid}/answer", item_id=item, choice=99)) == (400, "invalid_answer")
    assert code(post(client, f"{aid}/answer", item_id=item, text="x")) == (400, "invalid_answer")
    assert code(post(client, f"{aid}/answer", item_id="other", choice=0)) == \
        (409, "item_not_current")
    malformed = client.post(f"{BASE}/{aid}/answer", json={"request_id": "short", "item_id": item})
    assert malformed.status_code == 400 and "code" not in malformed.json()
    body = {"request_id": rid(), "item_id": item, "choice": 0}
    assert client.post(f"{BASE}/{aid}/answer", json=body).status_code == 200
    reused = client.post(f"{BASE}/{aid}/answer", json={**body, "choice": 1})
    assert code(reused) == (409, "request_id_reused")


def test_submit_error_codes(api):
    client, _ = api
    aid = started(client)["attempt_id"]
    sub = f"{aid}/sections"
    assert code(post(client, f"{sub}/reading/submit")) == (400, "confirmation_required")
    assert code(post(client, f"{sub}/reading/submit", confirmed=True, text="no")) == \
        (400, "invalid_request")
    assert code(post(client, f"{sub}/writing/submit", confirmed=True, text="x")) == \
        (409, "wrong_phase")
    assert post(client, f"{sub}/reading/submit", confirmed=True).json()["phase"] == "listening"
    assert code(post(client, f"{sub}/reading/submit", confirmed=True)) == (409, "section_locked")
    post(client, f"{sub}/listening/submit", confirmed=True)
    assert code(post(client, f"{sub}/writing/submit", confirmed=True)) == (400, "invalid_request")
    assert code(post(client, f"{sub}/writing/submit", confirmed=True, text="x" * 3001)) == \
        (400, "invalid_request")
    assert code(post(client, f"{aid}/answer", item_id="x", text="y")) == (409, "wrong_phase")
    assert client.post(f"{BASE}/{aid}/sections/maths/submit", json={
        "request_id": rid(), "confirmed": True}).status_code == 400


def test_finalize_cancel_and_closed_codes(api):
    client, _ = api
    aid = started(client)["attempt_id"]
    assert code(client.post(f"{BASE}/{aid}/finalize")) == (409, "wrong_phase")
    assert code(client.get(f"{BASE}/{aid}/trace")) == (409, "attempt_in_progress")
    assert code(post(client, f"{aid}/cancel")) == (400, "confirmation_required")
    cancelled = post(client, f"{aid}/cancel", confirmed=True)
    assert cancelled.status_code == 200 and cancelled.json()["phase"] == "cancelled"
    assert code(post(client, f"{aid}/cancel", confirmed=True)) == (409, "attempt_closed")
    assert code(post(client, f"{aid}/answer", item_id="x", choice=0)) == (409, "attempt_closed")
    assert client.get(f"{BASE}/{aid}/trace").status_code == 200  # closed: trace readable
    assert client.get(f"{BASE}/{aid}/result").json()["status"] == "processing"
