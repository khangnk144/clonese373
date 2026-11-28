"""Offline UC-01 eval cases (scripted W/S model, fixture bank, no network).

R/L estimates come from the real code engine; W/S bands are scripted, so they test plumbing only
and are never merged into the accuracy number."""

from agent.placement.bank import BankUnavailable
from agent.placement.policy import STOP_REASONS
from agent.placement.request_checks import PlacementError
from agent.writing.checks import compute_writing_band
from evals.placement_fixtures import (
    ScriptedPlacementModel,
    fixture_bank,
    untagged_fixture_bank,
)
from evals.placement_metrics import cluster_decisions as _decisions
from evals.placement_metrics import profile_metrics, replays_policy, threshold_violations
from evals.placement_profile_texts import SPEAKING, WRITING
from evals.placement_profiles import BY_ID, PROFILES
from evals.placement_simulator import (
    LEARNER,
    drive_to_finalizing,
    forbidden_keys,
    item_keys,
    make_service,
    rid,
    run_profile,
    trace_rows,
    walk_objective,
)

_RUNS: dict = {}  # profile id -> (envelope, views, trace rows); every profile runs once per process


def _run(pid, directory):
    if pid not in _RUNS:
        _RUNS[pid] = run_profile(BY_ID[pid], directory / pid)
    return _RUNS[pid]


def _bands(envelope):
    return {s["skill"]: s["band_estimate"] for s in envelope["result"]["skills"]}


def _within(band, reference):
    return band is not None and abs(band - reference) <= 1.0


def profile_band_low(directory):
    envelope, _, rows = _run("P01", directory)
    bands = _bands(envelope)
    assert _within(bands["reading"], 4.0) and _within(bands["listening"], 4.0), bands
    firsts = [r for r in _decisions(rows) if r["cluster_index"] == 1]
    assert [r["decision"] for r in firsts] == ["down", "down"]
    assert envelope["status"] == "ready"
    assert envelope["result"]["overall_estimate"] == compute_writing_band(list(bands.values()))


def profile_band_high(directory):
    envelope, _, rows = _run("P02", directory)
    bands = _bands(envelope)
    assert _within(bands["reading"], 7.5) and _within(bands["listening"], 7.5), bands
    for skill in ("reading", "listening"):
        assert "high" in [r["prior_difficulty"] for r in _decisions(rows) if r["skill"] == skill]


def profile_skewed(directory):
    envelope, _, _ = _run("P03", directory)
    bands = _bands(envelope)
    assert _within(bands["reading"], 7.0) and bands["writing"] == 5.0, bands
    assert "writing" in envelope["result"]["recommended_focus"]


def speaking_skipped(directory):
    envelope, _, _ = _run("P04", directory)
    speaking = envelope["result"]["skills"][3]
    assert (speaking["band_estimate"], speaking["band_range"], speaking["confidence"]) == \
        (None, [0.0, 9.0], "low")
    assert envelope["result"]["overall_estimate"] is None and envelope["status"] == "incomplete"
    assert "speaking" not in envelope["result"]["recommended_focus"]


def random_answers(directory):
    """Pinned seed 105: the random learner branches down and stops by a valid rule."""
    envelope, views, rows = _run("P05", directory)
    decisions = _decisions(rows)
    assert replays_policy(rows) and any(r["decision"] == "down" for r in decisions)
    assert all(r["stop_reason"] in STOP_REASONS for r in decisions if r["decision"] == "stop")
    assert max(v["counts"]["rl_presented"] for v in views) <= 30


def cap_never_exceeded(directory):
    choosers = {"oscillating": lambda view, key: "wrong" if key["level"] == "high" else "correct",
                "all_skip": lambda view, key: "skip"}
    presented = {}
    for name, chooser in choosers.items():
        service = make_service(directory / name)
        try:
            _, view = service.start(LEARNER, rid())
            views = walk_objective(service, view["attempt_id"], view, item_keys(fixture_bank()),
                                   chooser)
            presented[name] = max(v["counts"]["rl_presented"] for v in views)
            try:
                service.answer(LEARNER, view["attempt_id"], {"request_id": rid(),
                                                             "item_id": "x", "choice": 0})
                raise AssertionError("an answer after Reading/Listening must be refused")
            except PlacementError as error:
                assert error.code == "wrong_phase"
        finally:
            service.store.close()
    assert presented == {"oscillating": 30, "all_skip": 10}, presented
    return {"max_presented": presented}


def branch_trace_matches_rule(directory):
    runs = [_run(p["profile_id"], directory) for p in PROFILES]
    total = sum(len(_decisions(rows)) for _, _, rows in runs)
    assert all(replays_policy(rows) for _, _, rows in runs)
    violations = [v for _, _, rows in runs for v in threshold_violations(rows)]  # no decide()
    assert not violations, violations
    return {"cluster_decisions": total, "matching_rule": total, "threshold_violations": 0}


def _at_finalize(directory, invalid):
    """P09 answered in full; the scripted model returns `invalid` bad outputs first."""
    service, attempt_id, _ = drive_to_finalizing(
        BY_ID["P09"], directory, ScriptedPlacementModel(6.0, 6.0, invalid_times=invalid))
    return service, attempt_id


def schema_repair_two_then_valid(directory):
    service, attempt_id = _at_finalize(directory, 2)
    try:
        envelope = service.finalize(LEARNER, attempt_id)
    finally:
        service.store.close()
    repairs = [r for r in trace_rows(directory, envelope["run_id"])
               if r["event"] == "schema_repair"]
    assert envelope["status"] == "ready" and len(repairs) == 2


def schema_repair_exhausted(directory):
    service, attempt_id = _at_finalize(directory, 3)
    try:
        try:
            service.finalize(LEARNER, attempt_id)
            raise AssertionError("3 invalid outputs must fail finalize")
        except PlacementError as error:
            assert error.status == 502 and error.code == "estimator_failed"
            assert error.extra["envelope"]["status"] == "error" and "2 lần sửa" in error.detail
        assert service.get(LEARNER, attempt_id)["counts"]["answered"] > 0  # answers intact
        assert service.finalize(LEARNER, attempt_id)["status"] == "ready"  # retry, valid model
    finally:
        service.store.close()


def bank_insufficient(directory):
    bank = untagged_fixture_bank()
    service = make_service(directory, bank)
    try:
        service.start(LEARNER, rid())
        raise AssertionError("an untagged bank must not start")
    except BankUnavailable as error:
        assert error.code == "placement_bank_insufficient" and len(error.payload["missing"]) == 6
    finally:
        service.store.close()


def no_answer_key_leak(directory):
    views = [v for p in PROFILES for v in _run(p["profile_id"], directory)[1]]
    leaks = [sorted(forbidden_keys(v)) for v in views if forbidden_keys(v)]
    assert not leaks, leaks[:3]
    return {"responses_scanned": len(views)}


def trace_privacy(directory):
    text = "".join(str(r) for p in PROFILES for r in _run(p["profile_id"], directory)[2])
    learner = [WRITING[p["profile_id"]][:40] for p in PROFILES]
    learner += [a for p in PROFILES for a in SPEAKING[p["profile_id"]] if a] + ["xxxx"]
    assert not [s for s in learner if s in text]


def simulated_profiles_metric(directory):
    metrics = profile_metrics([(p, _run(p["profile_id"], directory)[0]) for p in PROFILES])
    assert metrics["rl_rate"] >= 0.70, metrics
    return metrics


PLACEMENT_CASES = [
    ("uc01_profile_band_4_0", profile_band_low),
    ("uc01_profile_band_7_5", profile_band_high),
    ("uc01_profile_skewed_r7_w5", profile_skewed),
    ("uc01_speaking_skipped", speaking_skipped),
    ("uc01_random_answers", random_answers),
    ("uc01_cap_never_exceeded", cap_never_exceeded),
    ("uc01_branch_trace_matches_rule", branch_trace_matches_rule),
    ("uc01_schema_repair_two_then_valid", schema_repair_two_then_valid),
    ("uc01_schema_repair_exhausted_clear_error", schema_repair_exhausted),
    ("uc01_bank_insufficient_structured_error", bank_insufficient),
    ("uc01_no_answer_key_leak", no_answer_key_leak),
    ("uc01_trace_privacy", trace_privacy),
    ("uc01_simulated_profiles_metric", simulated_profiles_metric),
]
