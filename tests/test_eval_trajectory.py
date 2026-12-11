import json

import pytest

from evals import cases, writing_agent_cases
from evals.fixtures import ScriptedModel, complete_session, make_service
from evals.trajectory import (
    ASSESSMENT_TRAJECTORY,
    assert_trajectory,
    check_trajectory,
    run_with,
    step_name,
)


def trace(*steps, run_id="r1"):
    """Events in the shape Trace writes: tool names become tool_completed events."""
    tools = {"load_skill", "retrieve_descriptors", "compute_band", "save_attempt"}
    return [{"run_id": run_id, "event": "tool_completed", "tool": s} if s in tools
            else {"run_id": run_id, "event": s} for s in steps]


def conditions(result):
    return [f["condition"] for f in result["failures"]]


def test_a_trace_meeting_every_condition_passes():
    events = trace("run_started", "load_skill", "retrieve_descriptors", "compute_band",
                   "final_validated", "run_completed")
    assert check_trajectory(events, ASSESSMENT_TRAJECTORY) == {"passed": True, "failures": []}


def test_missing_required_step_fails_and_says_what_is_expected():
    result = check_trajectory(trace("run_started", "load_skill"), {"required": ["compute_band"]})
    assert result["passed"] is False
    assert result["failures"] == [{"condition": "required: compute_band", "seen": "absent",
                                   "expected": "compute_band at least once"}]


def test_forbidden_step_fails_with_every_position():
    events = trace("run_started", "schema_repair", "load_skill", "schema_repair")
    result = check_trajectory(events, {"forbidden": ["schema_repair", "run_failed"]})
    assert result["failures"] == [{"condition": "forbidden: schema_repair", "seen": "at [1, 3]",
                                   "expected": "schema_repair never"}]


def test_order_fails_when_reversed_or_when_the_earlier_step_is_absent():
    declaration = {"order": [("load_skill", "retrieve_descriptors")]}
    reversed_ = check_trajectory(trace("retrieve_descriptors", "load_skill"), declaration)
    assert conditions(reversed_) == ["order: load_skill before retrieve_descriptors"]
    assert reversed_["failures"][0]["seen"] == "load_skill at 1, retrieve_descriptors at 0"
    absent = check_trajectory(trace("run_started", "retrieve_descriptors"), declaration)
    assert absent["failures"][0]["seen"] == "load_skill absent, retrieve_descriptors at 1"


def test_order_is_not_violated_when_only_the_earlier_step_ran():
    declaration = {"order": [("load_skill", "retrieve_descriptors")]}
    assert check_trajectory(trace("load_skill"), declaration)["passed"] is True


def test_every_failed_condition_is_reported_together():
    result = check_trajectory(trace("compute_band", "load_skill", "run_failed"), {
        "required": ["final_validated"], "forbidden": ["run_failed"],
        "order": [("load_skill", "compute_band")]})
    assert conditions(result) == ["required: final_validated", "forbidden: run_failed",
                                  "order: load_skill before compute_band"]


def test_assert_trajectory_raises_with_the_failures():
    with pytest.raises(AssertionError, match="required: compute_band"):
        assert_trajectory(trace("load_skill"), {"required": ["compute_band"]})


def test_run_with_returns_only_the_run_that_holds_the_step():
    events = trace("run_started", "save_attempt", run_id="a") + trace(
        "run_started", "compute_band", "run_completed", run_id="b")
    assert [step_name(e) for e in run_with(events, "compute_band")] == [
        "run_started", "compute_band", "run_completed"]
    assert run_with(events, "load_skill") == []


def speaking_events(directory, model=None):
    service, now = make_service(directory, model)
    complete_session(service, now)
    return [json.loads(line) for p in (directory / "traces").glob("*.jsonl")
            for line in p.read_text(encoding="utf-8").splitlines()]


def test_real_speaking_assessment_run_satisfies_the_declaration(tmp_path):
    final = run_with(speaking_events(tmp_path), "compute_band")
    assert check_trajectory(final, ASSESSMENT_TRAJECTORY)["passed"]


def test_real_speaking_run_with_a_schema_repair_violates_the_forbidden_step(tmp_path):
    class BadOnce(ScriptedModel):
        calls = 0

        def complete(self, messages, trace):
            self.calls += 1
            return "invalid json" if self.calls == 1 else super().complete(messages, trace)

    events = speaking_events(tmp_path, BadOnce())
    repaired = [run for run in {e["run_id"] for e in events}
                if any(e["event"] == "schema_repair" for e in events if e["run_id"] == run)]
    assert repaired
    result = check_trajectory([e for e in events if e["run_id"] in repaired], ASSESSMENT_TRAJECTORY)
    assert "forbidden: schema_repair" in conditions(result)


def test_the_eval_cases_that_use_the_declaration_pass(tmp_path):
    cases.full_session(tmp_path / "speaking")
    writing_agent_cases.normal_task1(tmp_path / "task1")
    writing_agent_cases.normal_task2(tmp_path / "task2")
