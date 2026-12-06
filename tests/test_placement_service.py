"""PlacementService over the LangGraph workflow: walk, resume, idempotency, guards, early ends."""

import pytest
from placement_api_support import ESSAY

from agent.placement.request_checks import PlacementError
from evals.placement_fixtures import fixture_bank, thin_fixture_bank
from evals.placement_simulator import LEARNER, finish, item_keys, make_service, rid, walk_objective

SPEAKING = ["I live in a small flat near the river with my family.",
            "I am a student and I study software engineering at university.",
            "At weekends I usually play football with my friends in the park.",
            "Yes, I like reading novels and short stories before I sleep.",
            "Because it helps me relax and I learn many new words."]


@pytest.fixture
def svc(tmp_path):
    service = make_service(tmp_path / "a")
    yield service
    service.store.close()


def start(service):
    return service.start(LEARNER, rid())[1]


def always(outcome):
    return lambda view, key: outcome


def code_of(call) -> PlacementError:
    with pytest.raises(PlacementError) as caught:
        call()
    return caught.value


def test_full_walk_reaches_a_ready_result(svc):
    view = start(svc)
    assert view["phase"] == "reading" and view["last_event"] == "started"
    assert view["step"] == {"cluster_index": 1, "position": 1, "of": 5}
    views = walk_objective(svc, view["attempt_id"], view, item_keys(fixture_bank()),
                           always("correct"))
    events = [v["last_event"] for v in views]
    assert events.count("section_completed") == 2 and "cluster_completed" in events
    assert views[-1]["phase"] == "writing" and views[-1]["awaiting_submit"] is True
    assert max(v["counts"]["rl_presented"] for v in views) <= 30
    finish(svc, view["attempt_id"], ESSAY, SPEAKING)
    envelope = svc.finalize(LEARNER, view["attempt_id"])
    assert envelope["status"] == "ready" and envelope["result"]["overall_estimate"] is not None
    assert [r["prior_difficulty"] for r in envelope["adaptive_trace"]] == \
        envelope["result"]["path"] == ["mid", "high", "high", "mid", "high", "high"]
    assert svc.finalize(LEARNER, view["attempt_id"]) == envelope  # stored, no model call


def test_resume_from_a_new_service_on_the_same_database(tmp_path):
    first = make_service(tmp_path / "a")
    view = start(first)
    keys = item_keys(fixture_bank())
    for _ in range(3):
        view = first.answer(LEARNER, view["attempt_id"], {
            "request_id": rid(), "item_id": view["current_item"]["item_id"], "skipped": True})[1]
    first.store.close()
    second = make_service(tmp_path / "a")  # a restarted server: new graph, new connection
    resumed = second.get(LEARNER, view["attempt_id"])
    assert resumed["current_item"] == view["current_item"] and resumed["counts"] == view["counts"]
    assert resumed["last_event"] is None and resumed["started_at"] == view["started_at"]
    walk_objective(second, view["attempt_id"], resumed, keys, always("wrong"))
    second.store.close()


def test_same_request_id_replays_and_a_different_body_is_refused(svc):
    view = start(svc)
    body = {"request_id": rid(), "item_id": view["current_item"]["item_id"], "choice": 0}
    first = svc.answer(LEARNER, view["attempt_id"], body)
    assert svc.answer(LEARNER, view["attempt_id"], body) == first  # nothing re-applied
    assert first[1]["counts"]["rl_presented"] == 2
    reused = {**body, "choice": 1}
    assert code_of(lambda: svc.answer(LEARNER, view["attempt_id"], reused)).code == \
        "request_id_reused"


def test_stale_item_wrong_type_and_wrong_phase_are_rejected_without_change(svc):
    view = start(svc)
    aid, item = view["attempt_id"], view["current_item"]
    svc.answer(LEARNER, aid, {"request_id": rid(), "item_id": item["item_id"], "skipped": True})
    stale = code_of(lambda: svc.answer(LEARNER, aid, {"request_id": rid(),
                                                      "item_id": item["item_id"], "choice": 0}))
    assert stale.code == "item_not_current" and stale.extra["current_item_id"] != item["item_id"]
    current = svc.get(LEARNER, aid)
    for bad in ({"choice": 9}, {"text": "five"}, {"choice": 0, "skipped": True}, {}):
        error = code_of(lambda: svc.answer(LEARNER, aid, {
            "request_id": rid(), "item_id": current["current_item"]["item_id"], **bad}))
        assert error.code == "invalid_answer"
    assert svc.get(LEARNER, aid)["counts"] == current["counts"]
    assert code_of(lambda: svc.submit(LEARNER, aid, "writing", {
        "request_id": rid(), "confirmed": True, "text": ""})).code == "wrong_phase"


def test_early_submit_ends_reading_and_locks_it(svc):
    view = start(svc)
    aid = view["attempt_id"]
    view = svc.answer(LEARNER, aid, {"request_id": rid(), "item_id": view["current_item"][
        "item_id"], "choice": 0})[1]
    assert code_of(lambda: svc.submit(LEARNER, aid, "reading", {
        "request_id": rid(), "confirmed": False})).code == "confirmation_required"
    after = svc.submit(LEARNER, aid, "reading", {"request_id": rid(), "confirmed": True})[1]
    assert after["phase"] == "listening" and after["last_event"] == "section_submitted"
    assert after["transition"] == {"completed_skill": "reading", "next_phase": "listening"}
    assert after["sections"]["reading"] == "completed"
    assert after["counts"]["skill_presented"]["reading"] == 2  # unserved items discarded
    assert code_of(lambda: svc.submit(LEARNER, aid, "reading", {
        "request_id": rid(), "confirmed": True})).code == "section_locked"


def test_all_skipped_sections_are_skipped_and_finalize_needs_no_model(tmp_path):
    service = make_service(tmp_path / "a", model=None)
    service.model_factory = None  # no model configured at all
    view = start(service)
    views = walk_objective(service, view["attempt_id"], view, item_keys(fixture_bank()),
                           always("skip"))
    assert views[-1]["sections"]["reading"] == "skipped" == views[-1]["sections"]["listening"]
    assert views[-1]["counts"]["rl_presented"] == 10  # insufficient_answers after one cluster each
    finish(service, view["attempt_id"], "   ", [])
    envelope = service.finalize(LEARNER, view["attempt_id"])
    assert envelope["status"] == "incomplete" and envelope["result"]["overall_estimate"] is None
    assert all(s["band_estimate"] is None and s["confidence"] == "low"
               for s in envelope["result"]["skills"])
    assert envelope["result"]["recommended_focus"] == ["reading", "listening", "writing"]  # nothing measured
    service.store.close()


def test_thin_bank_ends_with_level_exhausted(tmp_path):
    service = make_service(tmp_path / "a", thin_fixture_bank())
    view = start(service)
    walk_objective(service, view["attempt_id"], view, item_keys(thin_fixture_bank()),
                   always("correct"))
    finish(service, view["attempt_id"], ESSAY, SPEAKING)
    records = service.finalize(LEARNER, view["attempt_id"])["adaptive_trace"]
    assert [r["stop_reason"] for r in records if r["decision"] == "stop"] == \
        ["level_exhausted", "level_exhausted"]
    service.store.close()


def test_one_active_attempt_cancel_and_ownership(svc):
    request = rid()
    view = svc.start(LEARNER, request)[1]
    assert svc.start(LEARNER, request) == (201, view)  # start replay
    error = code_of(lambda: svc.start(LEARNER, rid()))
    assert error.code == "active_attempt_exists" and error.extra["attempt_id"] == view["attempt_id"]
    assert code_of(lambda: svc.get("other", view["attempt_id"])).code == "attempt_not_found"
    assert code_of(lambda: svc.cancel(LEARNER, view["attempt_id"], {
        "request_id": rid(), "confirmed": False})).code == "confirmation_required"
    cancel = {"request_id": rid(), "confirmed": True}
    cancelled = svc.cancel(LEARNER, view["attempt_id"], cancel)
    assert cancelled[1]["phase"] == "cancelled" and cancelled[1]["current_item"] is None
    assert svc.cancel(LEARNER, view["attempt_id"], cancel) == cancelled  # replayed
    assert code_of(lambda: svc.cancel(LEARNER, view["attempt_id"], {
        "request_id": rid(), "confirmed": True})).code == "attempt_closed"
    assert start(svc)["attempt_id"] != view["attempt_id"]  # a new attempt is allowed now
