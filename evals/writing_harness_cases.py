"""Offline UC-02 harness cases: every invariant violation must be rejected (TEST ONLY model)."""

import json

from agent.graph import AgentError
from agent.provider import ModelError
from evals import writing_essays as essays
from evals.writing_agent_cases import (
    SpyModel,
    assess,
    check_completed,
    events,
    expect_error,
)
from evals.writing_fixtures import ScriptedWritingModel, make_writing_service, trace_text


def rejected_after_repairs(directory, corrupt, item, essay, calls=None):
    """The corrupted run must end in AgentError, within 10 calls, keeping the failed attempt."""
    model = ScriptedWritingModel(corrupt)
    service, _ = make_writing_service(directory, model)
    expect_error(lambda: service.assess(item, essay), AgentError)
    assert model.calls <= 10 and (calls is None or model.calls == calls)
    saved = service.store.list()[0][0]
    assert saved.status == "failed" and saved.assessment is None and saved.essay == essay
    assert "2 lần sửa" in saved.error
    assert len([e for e in events(directory) if e["event"] == "schema_repair"]) == 2


def fabricated_evidence(directory):
    rejected_after_repairs(directory, "evidence", essays.T2_ITEM, essays.NORMAL_T2)


def cross_task_descriptor(directory):
    rejected_after_repairs(directory, "descriptor", essays.T1_ITEM, essays.NORMAL_T1)


def band_mismatch(directory):
    rejected_after_repairs(directory, "arithmetic", essays.T2_ITEM, essays.NORMAL_T2)


def repairs_then_error(directory):
    # first attempt + exactly two repairs = 3 model calls, then a clear error
    rejected_after_repairs(directory, "bad_json", essays.T2_ITEM, essays.NORMAL_T2, calls=3)


def unknown_or_foreign_tool(directory):
    rejected_after_repairs(directory / "unknown", "unknown_tool", essays.T2_ITEM, essays.NORMAL_T2,
                           calls=3)
    rejected_after_repairs(directory / "part", "wrong_test_part", essays.T1_ITEM, essays.NORMAL_T1)


def repair_succeeds_within_two(directory):
    class BadTwice(ScriptedWritingModel):
        def complete(self, messages, trace):
            if self.calls < 2:
                self.calls += 1
                return "invalid json"
            return super().complete(messages, trace)

    _, attempt = assess(directory, essays.T2_ITEM, essays.NORMAL_T2, BadTwice())
    check_completed(attempt, "task2")


def retry_after_model_failure(directory):
    class FailsOnce(ScriptedWritingModel):
        failed = False

        def complete(self, messages, trace):
            if not self.failed:
                self.failed = True
                raise ModelError("Synthetic timeout")
            return super().complete(messages, trace)

    service, _ = make_writing_service(directory, FailsOnce())
    expect_error(lambda: service.assess(essays.T2_ITEM, essays.NORMAL_T2), ModelError)
    saved = service.store.list()[0][0]
    assert saved.status == "failed" and saved.essay == essays.NORMAL_T2 and saved.checks
    done = service.retry(saved.attempt_id)
    assert done.status == "completed" and len(done.run_ids) == 2 and done.error is None
    second = [e for e in events(directory) if e["run_id"] == done.run_ids[1]]
    assert not any(e.get("tool") == "check_plagiarism" for e in second)  # only the model re-ran
    expect_error(lambda: service.retry(saved.attempt_id), ValueError)


def trace_privacy(directory):
    seen = []
    service, _ = make_writing_service(directory, SpyModel())
    attempt = service.assess(essays.T2_ITEM, essays.INJECTION_T2, callback=seen.append)
    secrets = [attempt.essay[:60], essays.INJECTION_SENTENCE]
    for criterion in attempt.assessment["criteria"]:
        secrets += [e["quote"] for e in criterion["evidence"]] + [criterion["comment"]]
    for correction in attempt.assessment["corrections"]:
        secrets += [correction["original"], correction["suggestion"], correction["reason"]]
    haystack = trace_text(directory) + json.dumps(seen, ensure_ascii=False)
    assert "final_validated" in haystack and "retrieve_descriptors" in haystack  # traces exist
    assert all(secret not in haystack for secret in secrets), "essay-derived text reached a trace"
    assert not any(sentence in haystack for sentence in essays.NORMAL_T2.split(". "))
    service.store.delete(attempt.attempt_id)
    expect_error(lambda: service.store.get(attempt.attempt_id), ValueError)

HARNESS_CASES = [
    ("writing_fabricated_evidence_rejected", fabricated_evidence),
    ("writing_cross_task_descriptor_rejected", cross_task_descriptor),
    ("writing_compute_band_mismatch_rejected", band_mismatch),
    ("writing_repairs_bounded_then_error", repairs_then_error),
    ("writing_repair_succeeds_within_two", repair_succeeds_within_two),
    ("writing_unknown_tool_denied", unknown_or_foreign_tool),
    ("writing_retry_after_model_failure", retry_after_model_failure),
    ("writing_trace_privacy", trace_privacy),
]
