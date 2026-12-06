"""UC-03 6.2 metrics on hand-built sessions (pure; the scripted-harness case needs langgraph)."""

from agent.models import Answer, Session
from evals.speaking_metrics import (
    evaluate_sessions,
    evidence_counts,
    ref_counts,
    retrieved_refs,
)

ANSWER = "I visit the riverside park with my sister because it is quiet and green."
REF = "speaking:lexical_resource:6:TEST"


def followup(quote, turn=1, **extra):
    return {"question": f"You said '{quote}'. Why is that?", "anchor_turn_id": turn,
            "anchor_quote": quote, **extra}


def session(followups, asked=None, assessment=None, sid="s1", points=None):
    answers = [Answer(turn_id=1, part=3, question="q", text=ANSWER)]
    asked = asked or [f["question"] for f in followups]
    return Session(
        session_id=sid, item_id="x", bank_item={}, bank_version="v", part="completed",
        created_at=0, current_question="q", answers=answers, followups=followups,
        asked_questions=asked, assessment=assessment,
        candidate_points=points if points is not None else [{"turn_id": 1, "quote": ANSWER}])


def assessment(quote="riverside park", start=None, ref=REF, criterion="lexical_resource"):
    start = ANSWER.find(quote) if start is None else start
    return {"transcript": ANSWER, "criteria": [{
        "criterion": criterion, "evidence": [
            {"quote": quote, "start_char": start, "end_char": start + len(quote)}],
        "descriptor_refs": [ref]}]}


def test_anchor_rate_counts_sessions_with_two_anchored_part3_questions():
    good = session([followup("riverside park"), followup("my sister")], sid="g")
    one = session([followup("riverside park"), followup("not in the answer")], sid="o")
    not_in_points = session([followup("riverside park"), followup("my sister")], sid="p",
                             points=[{"turn_id": 1, "quote": "something else entirely"}])
    no_part3 = session([], sid="n")
    metrics = evaluate_sessions([good, one, not_in_points, no_part3])
    assert metrics["sessions_with_part3_questions"] == 3
    assert metrics["part3_anchor_rate"] == round(1 / 3, 4)


def test_bank_question_without_anchor_is_not_counted():
    mixed = session([{"question": "bank", "source": "bank"}, followup("riverside park"),
                     followup("my sister")])
    assert evaluate_sessions([mixed])["part3_anchor_rate"] == 1.0


def test_duplicates_counted_against_earlier_questions():
    clean = session([followup("riverside park")], asked=["What do you study?", "Why walk?"])
    dup = session([followup("my sister")], asked=["What do you study?", "What do you study?"],
                  sid="d")
    metrics = evaluate_sessions([clean, dup])
    assert metrics["duplicate_questions"] == 1


def test_evidence_and_refs_validity():
    assert evidence_counts(assessment()) == (1, 1)
    assert evidence_counts(assessment(start=3)) == (0, 1)
    assert evidence_counts(None) == (0, 0)
    assert ref_counts(assessment(), None) == (1, 1)
    assert ref_counts(assessment(ref="writing:task2:x:6:t"), None) == (0, 1)
    assert ref_counts(assessment(criterion="fluency_coherence"), None) == (0, 1)  # wrong criterion
    assert ref_counts(assessment(), {REF}) == (1, 1)
    assert ref_counts(assessment(), {"speaking:lexical_resource:5:OTHER"}) == (0, 1)


def test_retrieved_refs_from_trace_rows():
    rows = [{"event": "final_validated", "task": "question", "descriptor_refs": ["q"]},
            {"event": "final_validated", "task": "assessment", "descriptor_refs": [REF]}]
    assert retrieved_refs(rows) == {REF}
    assert retrieved_refs([]) is None


def test_metrics_report_shape_with_traces():
    s = session([followup("riverside park"), followup("my sister")], assessment=assessment())
    rows = [{"event": "final_validated", "task": "assessment", "descriptor_refs": [REF]}]
    metrics = evaluate_sessions([s], {"s1": rows})
    assert metrics["evidence_valid_rate"] == 1.0 and metrics["refs_valid_rate"] == 1.0
    assert metrics["refs_retrieval_verified"] is True
    bad = evaluate_sessions([s], {"s1": [{"event": "final_validated", "task": "assessment",
                                           "descriptor_refs": []}]})
    assert bad["refs_valid_rate"] == 0.0
    assert evaluate_sessions([])["part3_anchor_rate"] is None
