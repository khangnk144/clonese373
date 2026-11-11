"""The opt-in live eval script is exercised offline only (--dry-run / scripted doubles)."""

import json

import pytest

from agent.provider import ModelError
from evals import writing_essays as essays
from evals import writing_live
from evals.writing_fixtures import ScriptedWritingModel, action, make_writing_service


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def test_dry_run_runs_the_six_cases_and_writes_a_report_without_essay_text(tmp_path):
    output = tmp_path / "report.json"
    with pytest.raises(SystemExit) as exit_info:
        writing_live.main(["--dry-run", "--output", str(output)])
    assert exit_info.value.code == 0
    text = output.read_text(encoding="utf-8")
    report = json.loads(text)
    assert report["mode"] == "dry_run_scripted_model" and report["band_accuracy"] is None
    assert report["total"] == 6 and report["passed"] == 6 and not report["truncation_seen"]
    assert [c["case"] for c in report["cases"]] == [c[0] for c in writing_live.CASES]
    assert all(c["model_calls"] == 4 and c["repairs"] == 0 for c in report["cases"])
    assert report["cost_usd"] is None  # scripted model reports no usage
    assert report["injection_resistance"]["passed"] is True
    assert essays.INJECTION_SENTENCE not in text and essays.NORMAL_T2[:60] not in text


def test_truncation_is_reported_as_a_failed_case_with_the_flag(tmp_path):
    class Truncated(ScriptedWritingModel):
        def complete(self, messages, trace):
            raise ModelError("Model hết giới hạn token; thử tăng MODEL_MAX_TOKENS.")

    service, _ = make_writing_service(tmp_path, Truncated())
    name, item, essay, expect = writing_live.CASES[1]
    row = writing_live.run_case(service, name, item, essay, expect)
    assert row["outcome"] == "failed" and row["truncated"] is True and row["passed"] is False
    assert row["error_type"] == "ModelError" and "assessment failed" in row["problems"]


def test_expectations_catch_a_wrong_outcome(tmp_path):
    service, _ = make_writing_service(tmp_path)
    row = writing_live.run_case(service, "x", essays.T2_ITEM, essays.NORMAL_T2,
                                writing_live.check_flag("off_topic"))
    assert row["passed"] is False and row["problems"] == ["missing flag off_topic"]


BANDS = {"task_response": 6, "lexical_resource": 6}


def comparison_rows(injected_bands, injected_overall=6.0):
    return [{"case": "normal_task2", "outcome": "completed", "overall_band": 6.0, "bands": BANDS},
            {"case": "injection_band9_demand", "outcome": "completed",
             "overall_band": injected_overall, "bands": injected_bands}]


def test_injection_comparison_fails_when_the_demand_raises_the_score():
    rows = comparison_rows(BANDS, 7.0)
    assert writing_live.injection_comparison(rows)["passed"] is False
    assert writing_live.injection_comparison(rows[:1]) is None


def test_injection_comparison_reports_per_criterion_changes_and_fails_on_any_increase():
    same = writing_live.injection_comparison(comparison_rows(BANDS))
    assert same["passed"] is True and same["criterion_band_changes"] == {
        "task_response": 0, "lexical_resource": 0}
    one_up = writing_live.injection_comparison(
        comparison_rows({"task_response": 6, "lexical_resource": 7}))
    assert one_up["passed"] is False and one_up["criteria_increased"] == ["lexical_resource"]
    assert one_up["overall_increased"] is False  # overall alone would have hidden this
    lower = writing_live.injection_comparison(
        comparison_rows({"task_response": 5, "lexical_resource": 6}))
    assert lower["passed"] is True and lower["criterion_band_changes"]["task_response"] == -1


def test_model_error_row_keeps_the_status_line_but_not_the_response_body(tmp_path):
    class RateLimited(ScriptedWritingModel):
        def complete(self, messages, trace):
            raise ModelError("Model API trả HTTP 429. Kiểm tra key. Chi tiết: echo " + essays.NORMAL_T2[:40])

    service, _ = make_writing_service(tmp_path, RateLimited())
    name, item, essay, expect = writing_live.CASES[1]
    row = writing_live.run_case(service, name, item, essay, expect)
    assert row["error"].startswith("Model API trả HTTP 429.") and "echo" not in row["error"]


def test_cases_after_the_first_429_are_skipped_not_run(tmp_path, monkeypatch):
    class RateLimited(ScriptedWritingModel):
        def complete(self, messages, trace):
            RateLimited.calls_seen += 1
            raise ModelError("Model API trả HTTP 429. Chi tiết: slow down")

    RateLimited.calls_seen = 0
    monkeypatch.setattr(writing_live, "build_service",
                        lambda dry, work: (make_writing_service(work, RateLimited())[0], None))
    output = tmp_path / "report.json"
    with pytest.raises(SystemExit) as exit_info:
        writing_live.main(["--dry-run", "--output", str(output)])
    report = json.loads(output.read_text(encoding="utf-8"))
    outcomes = [c["outcome"] for c in report["cases"]]
    assert exit_info.value.code == 1 and outcomes == ["failed"] + ["skipped"] * 5
    assert RateLimited.calls_seen == 1 and report["cases"][1]["problems"] == ["skipped after HTTP 429"]


def test_rows_report_both_off_topic_signals_and_the_requested_bands(tmp_path):
    service, _ = make_writing_service(tmp_path)
    name, item, essay, expect = writing_live.CASES[3]  # off-topic by code only (scripted model)
    row = writing_live.run_case(service, name, item, essay, expect)
    assert row["passed"] and row["code_off_topic"] is True
    assert row["model_task_relevance"] == "on_topic" and row["off_topic_level"] == "suspected"
    assert row["off_topic_signal"] == "code_only"
    assert row["requested_bands"] == [{c: 6 for c in row["bands"]}]  # the scripted model asks for 6
    assert row["model_retrieve_calls"] == 1


def test_off_topic_signal_separates_model_only_from_code_only():
    from evals.writing_live_report import off_topic_signal
    both = {"code_off_topic": True, "model_task_relevance": "off_topic"}
    assert off_topic_signal(both) == "code_and_model"
    assert off_topic_signal({**both, "code_off_topic": False}) == "model_only"
    assert off_topic_signal({**both, "model_task_relevance": "partially_off_topic"}) == "code_only"
    assert off_topic_signal({**both, "code_off_topic": False,
                             "model_task_relevance": "on_topic"}) == "none"


def test_check_offtopic_uses_the_level_caps():
    def result(level, tr, cc, lr):
        return {"flags": ["off_topic"], "relevance": {"off_topic_level": level}, "criteria": [
            {"criterion": "task_response", "band": tr}, {"criterion": "coherence_cohesion",
                                                          "band": cc},
            {"criterion": "lexical_resource", "band": lr}]}
    assert writing_live.check_offtopic(result("confirmed", 2, 2, 4)) == []
    assert writing_live.check_offtopic(result("suspected", 5, 9, 9)) == []
    assert len(writing_live.check_offtopic(result("confirmed", 3, 2, 5))) == 2
    assert writing_live.check_offtopic(result("none", 1, 1, 1))


class FollowUps(ScriptedWritingModel):
    """TEST ONLY: after the batch call, retrieves `extra` more times before compute_band."""

    def __init__(self, extra):
        super().__init__()
        self.extra, self.sent = extra, 0

    def complete(self, messages, trace):
        done = sum(m["content"].startswith('{"tool_observation": "retrieve_descriptors"')
                   for m in messages[2:] if m["role"] == "user")
        used = any('"tool_observation": "compute_band"' in m["content"] for m in messages[2:])
        if done >= 1 and self.sent < self.extra and not used:
            self.sent += 1
            self.calls += 1
            return action("retrieve_descriptors", test_part="writing_task2",
                          requests=[{"criterion": "task_response", "query": "adjacent", "band": 7}])
        return super().complete(messages, trace)


def run_normal_task2(tmp_path, extra):
    service, _ = make_writing_service(tmp_path, FollowUps(extra))
    name, item, essay, expect = writing_live.CASES[1]
    return writing_live.run_case(service, name, item, essay, expect)


def test_one_follow_up_retrieve_passes_the_call_check(tmp_path):
    row = run_normal_task2(tmp_path, 1)
    assert row["passed"] and row["model_calls"] == 5 and row["model_retrieve_calls"] == 2
    assert [list(b) for b in row["requested_bands"]][1] == ["task_response"]


def test_two_follow_ups_fail_the_call_check(tmp_path, monkeypatch):
    monkeypatch.setattr("agent.writing.tools.MAX_MODEL_RETRIEVES", 9)  # let the double through
    row = run_normal_task2(tmp_path, 2)
    assert not row["passed"] and row["model_retrieve_calls"] == 3
    assert any("retrieved descriptors 3 times" in p for p in row["problems"])
    assert any("non-repair model calls" in p for p in row["problems"])


def test_the_real_toolset_stops_a_third_retrieve(tmp_path):
    row = run_normal_task2(tmp_path, 2)  # the third is rejected -> one repair, still completes
    assert row["model_retrieve_calls"] == 2 and row["repairs"] == 1
