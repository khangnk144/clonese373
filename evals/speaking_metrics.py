"""UC-03 section 6.2 metrics over a set of finished Speaking sessions (offline, no model needed).

  part3_anchor_rate    AC2: share of sessions with >= 2 Part 3 questions whose anchor_quote is in
                       candidate_points (and verbatim in the candidate's answer). Target >= 0.80.
  duplicate_questions  AC3: number of asked questions that repeat an earlier one (target 0).
  evidence_valid_rate  share of evidence quotes whose transcript offsets reproduce the quote.
  refs_valid_rate      share of descriptor_refs that are Speaking chunks of the right criterion and,
                       when the run traces are given, were retrieved in that run (section 6.2).

Pure code over `Session` objects: the scripted offline harness feeds it here, a live run can feed it
real sessions the same way (`evaluate_sessions(sessions, events)`)."""

import json
import re
from pathlib import Path

from agent.duplicates import duplicate_question

MIN_ANCHORED_PART3 = 2
TARGET_ANCHOR_RATE = 0.8
_REF = re.compile(r"speaking:([a-z_]+):[1-9]:[0-9a-zA-Z_.\-]+")


def generated_part3(session) -> list[dict]:
    """Part 3 follow-ups produced by the agent (the bank's own first question has no anchor)."""
    return [f for f in session.followups if "anchor_quote" in f]


def anchored(session, followup: dict) -> bool:
    """anchor_quote sits in a stored candidate point of that turn and verbatim in the answer."""
    quote, turn = followup.get("anchor_quote"), followup.get("anchor_turn_id")
    answer = next((a for a in session.answers if a.turn_id == turn), None)
    return bool(
        quote and answer and quote in answer.text
        and any(p["turn_id"] == turn and quote in p["quote"] for p in session.candidate_points))


def duplicates_in(session) -> int:
    asked = session.asked_questions
    return sum(duplicate_question(question, asked[:index]) for index, question in enumerate(asked))


def retrieved_refs(events: list[dict]) -> set[str] | None:
    """Chunk ids retrieved during the ASSESSMENT run(s) of one session, from its trace rows."""
    found = None
    for event in events:
        if event.get("event") == "final_validated" and event.get("task") == "assessment":
            found = (found or set()) | set(event.get("descriptor_refs") or [])
    return found


def evidence_counts(assessment: dict | None) -> tuple[int, int]:
    """(valid, total) evidence quotes of the assessed criteria."""
    valid = total = 0
    transcript = (assessment or {}).get("transcript", "")
    for criterion in (assessment or {}).get("criteria", []):
        for evidence in criterion.get("evidence", []):
            total += 1
            valid += transcript[evidence["start_char"]:evidence["end_char"]] == evidence["quote"]
    return valid, total


def ref_counts(assessment: dict | None, retrieved: set[str] | None) -> tuple[int, int]:
    valid = total = 0
    for criterion in (assessment or {}).get("criteria", []):
        for ref in criterion.get("descriptor_refs", []):
            total += 1
            match = _REF.fullmatch(ref)
            ok = bool(match) and match[1] == criterion["criterion"]
            valid += ok and (retrieved is None or ref in retrieved)
    return valid, total


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def evaluate_sessions(sessions: list, events_by_session: dict | None = None) -> dict:
    """`events_by_session`: session_id -> trace rows (to check refs were really retrieved)."""
    with_part3 = [s for s in sessions if generated_part3(s)]
    passing = [s for s in with_part3
               if sum(anchored(s, f) for f in generated_part3(s)) >= MIN_ANCHORED_PART3]
    ev_valid = ev_total = ref_valid = ref_total = 0
    for session in sessions:
        valid, total = evidence_counts(session.assessment)
        ev_valid, ev_total = ev_valid + valid, ev_total + total
        events = (events_by_session or {}).get(session.session_id)
        retrieved = retrieved_refs(events) if events is not None else None
        valid, total = ref_counts(session.assessment, retrieved)
        ref_valid, ref_total = ref_valid + valid, ref_total + total
    return {
        "sessions": len(sessions), "sessions_with_part3_questions": len(with_part3),
        "part3_anchor_rate": _rate(len(passing), len(with_part3)),
        "part3_anchor_target": TARGET_ANCHOR_RATE,
        "duplicate_questions": sum(duplicates_in(s) for s in sessions),
        "evidence_valid_rate": _rate(ev_valid, ev_total), "evidence_checked": ev_total,
        "refs_valid_rate": _rate(ref_valid, ref_total), "refs_checked": ref_total,
        "refs_retrieval_verified": bool(events_by_session),
    }


def read_events(directory: Path, session) -> list[dict]:
    rows = []
    for run_id in session.run_ids:
        path = directory / f"{run_id}.jsonl"
        if path.exists():
            rows += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                     if line.strip()]
    return rows


OFFLINE_ANSWER_SETS = {
    "default": None,
    "short": ["Yes.", "I don't know.", "Yes."] * 3,
    "off_topic": ["I prefer talking about football and cooking today."] * 9,
}


def offline_sessions(directory: Path, count: int = 8):
    """`count` completed full sessions from the scripted harness (varied answers, TEST ONLY)."""
    from evals.fixtures import SYNTHETIC_ANSWERS, complete_session, make_service

    sessions, events = [], {}
    for index in range(count):
        service, now = make_service(directory / f"s{index}")
        answers = list(SYNTHETIC_ANSWERS)
        if index % 4 == 1:
            answers = ["Yes.", "I don't know.", "Yes."] * 3
        elif index % 4 == 2:
            answers = ["I prefer talking about football and cooking today."] * 9
        elif index % 4 == 3:
            answers = [f"{text} Also, number {index} matters to me." for text in answers]
        session = complete_session(service, now, answers)
        sessions.append(session)
        events[session.session_id] = read_events(directory / f"s{index}" / "traces", session)
    return sessions, events


def offline_session_metrics(directory: Path) -> dict:
    """Eval case `uc03_session_metrics_offline` (scripted model: plumbing, not live quality)."""
    sessions, events = offline_sessions(directory)
    metrics = evaluate_sessions(sessions, events)
    assert metrics["part3_anchor_rate"] >= TARGET_ANCHOR_RATE, metrics
    assert metrics["duplicate_questions"] == 0, metrics
    assert metrics["evidence_valid_rate"] == 1.0 and metrics["refs_valid_rate"] == 1.0, metrics
    return {**metrics, "model": "SCRIPTED_OFFLINE_ONLY"}


SPEAKING_METRIC_CASES = [("uc03_session_metrics_offline", offline_session_metrics)]
