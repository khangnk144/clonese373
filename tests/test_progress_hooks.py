"""Gradebook hooks and learner-view masking (pure: no HTTP, no model)."""

from types import SimpleNamespace

import pytest

from agent.panel.models import ExaminerResult, PanelResult, Usage
from agent.progress.hooks import (
    panel_ai_band,
    record_panel_result,
    record_speaking_session,
    record_writing_attempt,
    round_half,
    speaking_weaknesses,
    writing_confidence,
    writing_weaknesses,
)
from agent.progress.store import ProgressStore
from agent.progress.view_masking import (
    mask_attempt_view,
    mask_panel_view,
    mask_session_view,
    mask_trace_rows,
)

NOW = 2_000_000_000.0
W_CRITERIA = ["task_response", "coherence_cohesion", "lexical_resource",
              "grammatical_range_accuracy"]


@pytest.fixture
def store(tmp_path):
    return ProgressStore(tmp_path / "progress.sqlite3", clock=lambda: NOW)


def writing_assessment(overall=6.0, flags=(), corrections=None, task="task2"):
    return {
        "task_type": task, "overall_band": overall, "flags": list(flags),
        "criteria": [{"criterion": c, "band": 6} for c in W_CRITERIA],
        "corrections": corrections if corrections is not None else [
            {"original": "a", "suggestion": "b", "reason": "xxxxx", "category": "lexis"},
            {"original": "c", "suggestion": "d", "reason": "xxxxx", "category": "grammar"},
            {"original": "e", "suggestion": "f", "reason": "xxxxx", "category": "lexis"}],
    }


def test_round_half():
    assert [round_half(x) for x in (6.0, 6.25, 6.5, 6.75, 7.25)] == [6.0, 6.5, 6.5, 7.0, 7.5]


def test_writing_weaknesses_and_confidence():
    assert writing_weaknesses(writing_assessment()["corrections"]) == [
        "writing.lexis", "writing.grammar"]
    assert writing_weaknesses(None) == []
    assert writing_confidence([]) == "medium"
    assert writing_confidence(["under_length"]) == "medium"
    for flag in ("off_topic", "possible_plagiarism", "injection_detected"):
        assert writing_confidence([flag]) == "low"
    assert writing_confidence([], repairs_exhausted=True) == "low"


def test_record_writing_attempt_stores_contract_fields(store):
    record = record_writing_attempt(store, "l-a", writing_assessment(), "att1")
    assert (record.skill, record.uc, record.task, record.attempt_ref) == (
        "writing", "uc02", "task2", "att1")
    assert record.ai_band == 6.0 and record.confidence == "medium"
    assert set(record.criteria) == set(W_CRITERIA)
    assert record.weaknesses == ["writing.lexis", "writing.grammar"]
    assert record.review_status == "not_required"
    assert record_writing_attempt(store, "l-a", writing_assessment(), "att1") == record


def test_writing_integrity_flag_goes_to_review(store):
    record = record_writing_attempt(
        store, "l-a", writing_assessment(flags=["possible_plagiarism"]), "att2")
    assert record.confidence == "low" and record.review_status == "pending"
    assert record.review_reason == "integrity_flag"


def speaking_session(answers=None, bands=(6.0, 5.0, 6.0), part="completed", mode="full"):
    names = ("fluency_coherence", "lexical_resource", "grammatical_range_accuracy")
    criteria = [{"criterion": n, "band": b} for n, b in zip(names, bands, strict=True)]
    criteria.append({"criterion": "pronunciation", "band": None, "status": "not_assessed"})
    answers = answers if answers is not None else [
        SimpleNamespace(part=1, text="word " * 30), SimpleNamespace(part=2, text="word " * 5)]
    assessment = {"criteria": criteria, "overall_band": 5.5, "confidence": "medium", "flags": []}
    return SimpleNamespace(session_id="s1", mode=mode, part=part, answers=answers,
                           assessment=assessment if part == "completed" else None)


def test_speaking_weaknesses():
    session = speaking_session()
    assert speaking_weaknesses(session.assessment, session.answers) == ["speaking.lexis"]
    short = [SimpleNamespace(part=1, text="yes it is"), SimpleNamespace(part=1, text="no")]
    assert speaking_weaknesses(session.assessment, short)[0] == "speaking.short_part1"
    assert speaking_weaknesses(speaking_session(bands=(7, 7, 7)).assessment, []) == []


def test_record_speaking_session(store):
    record = record_speaking_session(store, "l-a", speaking_session())
    assert (record.skill, record.uc, record.task) == ("speaking", "uc03", "full")
    assert record.criteria == {
        "fluency_coherence": 6.0, "lexical_resource": 5.0, "grammatical_range_accuracy": 6.0,
        "pronunciation": None}
    assert record.ai_band == 5.5 and record.confidence == "medium"
    assert record.weaknesses == ["speaking.lexis"]
    assert record_speaking_session(store, "l-a", speaking_session(part="part3")) is None


def examiner(tag, overall, bands):
    return ExaminerResult(
        examiner_id=tag, role="r", model="m", prompt_version="p", input_sha256="x",
        user_input_sha256="y", run_id="r" * 32, overall_band=overall, criteria_bands=bands,
        off_topic_signal=False, usage=Usage(),
        assessment={"overall_band": overall, "criteria": [],
                    "corrections": [{"category": "cohesion"}]})


def panel_result(status="consensus", final=6.0, a=6.0, b=7.0, **extra):
    ba = dict.fromkeys(W_CRITERIA, 6)
    bb = dict.fromkeys(W_CRITERIA, 7)
    fields = {"final_bands": dict.fromkeys(W_CRITERIA, final), "final_overall": final}
    if status == "escalated_to_teacher":
        fields = {"final_bands": None, "final_overall": None}
    return PanelResult(run_id="a" * 32, item_id="wr", task_type="task2", status=status,
                       examiners=[examiner("A", a, ba), examiner("B", b, bb)], **fields, **extra)


def test_panel_ai_band_is_final_or_provisional_mean():
    assert panel_ai_band(panel_result(final=6.5)) == 6.5
    assert panel_ai_band(panel_result("escalated_to_teacher", a=6.0, b=7.0)) == 6.5
    assert panel_ai_band(panel_result("escalated_to_teacher", a=6.0, b=6.5)) == 6.5  # 6.25


def test_record_panel_result_consensus_and_escalated(store):
    done = record_panel_result(store, "l-a", panel_result())
    assert (done.uc, done.skill, done.attempt_ref) == ("uc07", "writing", "a" * 32)
    assert done.review_status == "not_required" and done.confidence == "high"
    assert done.weaknesses == ["writing.cohesion"]

    escalated = panel_result("escalated_to_teacher")
    escalated = escalated.model_copy(update={"run_id": "b" * 32})
    record = record_panel_result(store, "l-a", escalated)
    assert record.review_status == "pending"
    assert record.review_reason == "moderator_escalated" and record.ai_band == 6.5
    assert record.criteria["task_response"] == 6.5


def test_failed_panel_result_records_nothing(store):
    failed = PanelResult(run_id="c" * 32, item_id="wr", task_type="task2", status="failed")
    assert record_panel_result(store, "l-a", failed) is None
    assert store.list_records("l-a") == []


# ---- masking -----------------------------------------------------------------------------
def stored(store, status, **kw):
    record = record_writing_attempt(store, "l-a", writing_assessment(**kw), f"m-{status}")
    if status == "pending":
        assert record.review_status == "pending"
    return record


def pending_record(store):
    return stored(store, "pending", flags=["off_topic"])


def view_of(assessment):
    return {"attempt_id": "x", "status": "completed", "assessment": assessment}


def test_pending_writing_attempt_hides_every_band(store):
    masked = mask_attempt_view(view_of(writing_assessment()), pending_record(store))
    assessment = masked["assessment"]
    assert assessment["overall_band"] is None
    assert all(c["band"] is None for c in assessment["criteria"])
    assert assessment["band_review"]["band_hidden"] is True
    assert assessment["band_review"]["label"] == "Đang chờ giáo viên duyệt"


def test_visible_band_passes_with_label(store):
    record = stored(store, "not_required")
    masked = mask_attempt_view(view_of(writing_assessment()), record)["assessment"]
    assert masked["overall_band"] == 6.0 and masked["criteria"][0]["band"] == 6
    assert masked["band_review"]["band_source"] == "ai_estimate"


def test_adjusted_shows_teacher_band_and_rejected_hides(store):
    record = pending_record(store)
    store.apply_review(record.record_id, decision="adjust", reviewer_id="t-ha", teacher_band=5.0)
    record = store.get_record(record.record_id)
    assert record.review_status == "adjusted"
    masked = mask_attempt_view(view_of(writing_assessment()), record)["assessment"]
    assert masked["overall_band"] == 5.0
    assert masked["band_review"]["band_source"] == "teacher_adjusted"
    other = record_writing_attempt(store, "l-a", writing_assessment(flags=["off_topic"]), "rej")
    store.apply_review(other.record_id, decision="reject", reviewer_id="t-ha")
    hidden = mask_attempt_view(view_of(writing_assessment()),
                               store.get_record(other.record_id))["assessment"]
    assert hidden["overall_band"] is None


def test_mask_leaves_input_untouched_and_no_record_means_no_change(store):
    original = view_of(writing_assessment())
    mask_attempt_view(original, pending_record(store))
    assert original["assessment"]["overall_band"] == 6.0
    assert mask_attempt_view(original, None) is original
    assert mask_session_view({"assessment": None}, pending_record(store)) == {"assessment": None}


def test_pending_panel_view_hides_all_bands(store):
    result = panel_result("escalated_to_teacher")
    record = record_panel_result(store, "l-a", result)
    view = {"run_id": result.run_id, "result": result.model_dump(mode="json")}
    masked = mask_panel_view(view, record)["result"]
    assert masked["final_overall"] is None and masked["final_bands"] is None
    assert masked["provisional"] is None
    assert all(e["overall_band"] is None and e["criteria_bands"] == {}
               for e in masked["examiners"])
    assert masked["band_review"]["band_source"] == "pending_review"
    assert view["result"]["examiners"][0]["overall_band"] == 6.0  # original not mutated


def test_panel_view_consensus_keeps_band(store):
    result = panel_result(final=6.5)
    record = record_panel_result(store, "l-a", result)
    view = {"result": result.model_dump(mode="json")}
    masked = mask_panel_view(view, record)["result"]
    assert masked["final_overall"] == 6.5 and masked["band_review"]["band"] == 6.5


def test_trace_rows_scrubbed_only_when_hidden(store):
    rows = [{"event": "run_completed", "overall_band": 6.5, "flags": []},
            {"event": "tool_completed", "arguments": {"bands": [6, 6, 6, 6]},
             "result": {"overall_band": 6.0}},
            {"event": "panel_final", "final_overall": 6.0, "final_bands": {"a": 6}, "status": "x"}]
    hidden = mask_trace_rows(rows, pending_record(store))
    assert hidden[0]["overall_band"] is None and hidden[0]["event"] == "run_completed"
    assert hidden[1]["arguments"]["bands"] is None and hidden[1]["result"]["overall_band"] is None
    assert hidden[2]["final_overall"] is None and hidden[2]["status"] == "x"
    assert mask_trace_rows(rows, stored(store, "not_required")) is rows
    assert mask_trace_rows(rows, None) is rows
