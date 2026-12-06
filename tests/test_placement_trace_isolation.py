"""An open placement attempt's trace (cluster decisions, accuracy) is reachable only through the
placement trace route, which refuses it until the attempt closes."""

from types import SimpleNamespace

import pytest
from placement_api_support import build

from api.lookup import read_trace
from evals.placement_fixtures import answer_for, fixture_bank
from evals.placement_simulator import item_keys, rid

BASE = "/api/placement/attempts"


@pytest.fixture
def mid_test(tmp_path):
    """One attempt with a full Reading cluster answered, so `cluster_decided` is in its trace."""
    client, service = build(tmp_path)
    keys = item_keys(fixture_bank())
    view = client.post(BASE, json={"request_id": rid()}).json()
    for _ in range(5):
        item = view["current_item"]["item_id"]
        view = client.post(f"{BASE}/{view['attempt_id']}/answer", json={
            "request_id": rid(), "item_id": item, **answer_for(keys[item], True)}).json()
    assert view["phase"] == "reading" and view["counts"]["rl_presented"] == 6
    yield client, service, view, tmp_path / "traces"
    service.store.close()


def test_open_attempt_trace_is_refused_by_the_placement_route(mid_test):
    client, _, view, _ = mid_test
    response = client.get(f"{BASE}/{view['attempt_id']}/trace")
    assert response.status_code == 409 and response.json()["code"] == "attempt_in_progress"


def test_srs_trace_route_cannot_read_a_placement_run(mid_test):
    client, _, view, _ = mid_test
    assert client.get(f"/api/srs/trace/{view['run_id']}").status_code == 404


def test_speaking_session_trace_route_cannot_read_a_placement_run(mid_test):
    client, _, view, _ = mid_test
    assert client.get(f"/api/sessions/{view['run_id']}/trace").status_code == 404


def test_generic_trace_reader_never_returns_placement_rows(mid_test):
    """The reader behind the speaking-session and writing trace routes: a stored or imported
    record listing a placement run_id still gets nothing."""
    _, _, view, trace_dir = mid_test
    assert read_trace(SimpleNamespace(run_ids=[view["run_id"]]), trace_dir) == []


def test_placement_trace_route_serves_the_rows_once_the_attempt_is_closed(mid_test):
    client, _, view, _ = mid_test
    aid = view["attempt_id"]
    cancelled = client.post(f"{BASE}/{aid}/cancel", json={"request_id": rid(), "confirmed": True})
    assert cancelled.status_code == 200
    rows = client.get(f"{BASE}/{aid}/trace").json()
    assert {r["run_id"] for r in rows} == {view["run_id"]}
    assert [r["event"] for r in rows].count("cluster_decided") == 1
