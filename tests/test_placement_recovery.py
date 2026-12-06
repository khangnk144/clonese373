"""A step that fails after its gate, or a process that dies between two writes, never locks the
learner out: the next call finishes the step, cancel always works, a stale active row is ignored."""

import pytest

import agent.placement.objective_nodes as objective_nodes
from agent.placement.request_checks import PlacementError
from evals.placement_fixtures import ScriptedPlacementModel
from evals.placement_profiles import BY_ID
from evals.placement_simulator import LEARNER, drive_to_finalizing, make_service, rid, trace_rows

CANCEL = {"confirmed": True}


@pytest.fixture
def svc(tmp_path):
    service = make_service(tmp_path / "a")
    yield service
    service.store.close()


def failing_scorer(monkeypatch, times: int | None):
    """Make `score_item` raise `times` times (None = always), as a transient disk/db error would."""
    real, calls = objective_nodes.score_item, {"n": 0}

    def score(item, action):
        calls["n"] += 1
        if times is None or calls["n"] <= times:
            raise OSError("transient failure")
        return real(item, action)
    monkeypatch.setattr(objective_nodes, "score_item", score)
    return calls


def stuck_attempt(svc, monkeypatch, times):
    _, view = svc.start(LEARNER, rid())
    body = {"request_id": rid(), "item_id": view["current_item"]["item_id"], "choice": 0}
    failing_scorer(monkeypatch, times)
    with pytest.raises(OSError):
        svc.answer(LEARNER, view["attempt_id"], body)
    snap = svc.graph.get_state({"configurable": {"thread_id": view["attempt_id"]}})
    assert snap.next == ("record_answer",) and not snap.interrupts
    return view, body


def refused(call) -> PlacementError:
    with pytest.raises(PlacementError) as caught:
        call()
    return caught.value


@pytest.mark.parametrize("same_request", [True, False])
def test_answer_after_a_failed_step_finishes_it_once_and_asks_to_resync(svc, monkeypatch,
                                                                        same_request):
    view, body = stuck_attempt(svc, monkeypatch, times=1)
    aid, first = view["attempt_id"], body["item_id"]
    retry = body if same_request else {**body, "request_id": rid()}
    error = refused(lambda: svc.answer(LEARNER, aid, retry))
    assert (error.status, error.code) == (409, "item_not_current")
    now = svc.get(LEARNER, aid)
    assert error.extra["current_item_id"] == now["current_item"]["item_id"] != first
    assert now["counts"]["rl_presented"] == 2 and now["counts"]["answered"] == 1  # applied once
    nxt = svc.answer(LEARNER, aid, {"request_id": rid(), "item_id": now["current_item"]["item_id"],
                                    "skipped": True})[1]
    assert nxt["counts"]["rl_presented"] == 3


def test_cancel_works_on_an_attempt_whose_step_keeps_failing(svc, monkeypatch, tmp_path):
    view, body = stuck_attempt(svc, monkeypatch, times=None)
    aid = view["attempt_id"]
    with pytest.raises(OSError):  # the failure persists: the attempt stays stuck
        svc.answer(LEARNER, aid, {**body, "request_id": rid()})
    status, cancelled = svc.cancel(LEARNER, aid, {"request_id": rid(), **CANCEL})
    assert status == 200 and cancelled["phase"] == "cancelled"
    assert cancelled["current_item"] is None
    events = [r["event"] for r in trace_rows(tmp_path / "a", view["run_id"])]
    assert "attempt_cancelled" in events
    assert refused(lambda: svc.answer(LEARNER, aid, body)).code == "attempt_closed"
    assert svc.start(LEARNER, rid())[0] == 201  # no longer the learner's active attempt


def test_cancel_works_after_finalize_crashed_mid_way(tmp_path):
    class Crashing(ScriptedPlacementModel):
        def complete(self, messages, trace, **kwargs):
            raise TypeError("unexpected provider bug")

    service, aid, _ = drive_to_finalizing(BY_ID["P09"], tmp_path / "a", Crashing())
    try:
        with pytest.raises(TypeError):
            service.finalize(LEARNER, aid)
        error = refused(lambda: service.answer(LEARNER, aid, {"request_id": rid(),
                                                              "item_id": "x", "skipped": True}))
        assert error.code == "wrong_phase"
        assert service.cancel(LEARNER, aid, {"request_id": rid(), **CANCEL})[1]["phase"] == \
            "cancelled"
    finally:
        service.store.close()


def test_active_row_without_a_checkpoint_does_not_block_start(svc):
    """The process died between creating the row and the first checkpoint."""
    svc.store.create("f" * 32, LEARNER)
    status, view = svc.start(LEARNER, rid())
    assert status == 201 and view["attempt_id"] != "f" * 32
    assert svc.store.get("f" * 32)["active"] is False


def test_completed_attempt_left_marked_active_does_not_block_start(tmp_path):
    """The process died between the final checkpoint and marking the row inactive."""
    service, aid, _ = drive_to_finalizing(BY_ID["P09"], tmp_path / "a")
    try:
        assert service.finalize(LEARNER, aid)["status"] == "ready"
        service.store.record(aid, active=True)
        status, view = service.start(LEARNER, rid())
        assert status == 201 and view["attempt_id"] != aid
        assert service.store.get(aid)["active"] is False
    finally:
        service.store.close()


def test_open_attempt_still_blocks_a_second_start(svc):
    _, view = svc.start(LEARNER, rid())
    error = refused(lambda: svc.start(LEARNER, rid()))
    assert error.code == "active_attempt_exists" and error.extra["attempt_id"] == view["attempt_id"]
