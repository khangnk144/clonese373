"""Turn finished UC-02 / UC-03 / UC-07 results into gradebook records. Pure code, no HTTP.

Every function takes the ProgressStore explicitly and returns the stored ScoreRecord. Callers
(the API layer) decide when to call them and swallow failures: recording a score must never
fail the learner's request. Nothing here reads or stores essay/answer text."""

import math

from agent.progress.models import INTEGRITY_FLAGS, ScoreRecord

WRITING_CATEGORY_CODES = {
    "grammar": "writing.grammar",
    "lexis": "writing.lexis",
    "cohesion": "writing.cohesion",
    "task": "writing.task",
}
SPEAKING_CRITERION_CODES = {
    "fluency_coherence": "speaking.fluency",
    "lexical_resource": "speaking.lexis",
    "grammatical_range_accuracy": "speaking.grammar",
}
SPEAKING_CRITERIA = (*SPEAKING_CRITERION_CODES, "pronunciation")
WEAK_BAND = 5.5  # a Speaking criterion at or below this becomes a weakness
SHORT_PART1_WORDS = 15  # average words per Part 1 answer below this = "short answers"
MAX_SPEAKING_WEAKNESSES = 3


def round_half(value: float) -> float:
    """Nearest 0.5, halves rounded up (6.25 -> 6.5, 6.75 -> 7.0)."""
    return math.floor(value * 2 + 0.5) / 2


def writing_weaknesses(corrections) -> list[str]:
    """Correction categories -> weakness codes, first-seen order, no duplicates."""
    codes: list[str] = []
    for correction in corrections or []:
        category = correction.get("category") if isinstance(correction, dict) else None
        code = WRITING_CATEGORY_CODES.get(category)
        if code and code not in codes:
            codes.append(code)
    return codes


def writing_confidence(flags, repairs_exhausted: bool = False) -> str:
    """low when an integrity flag is raised or the validator repairs ran out, else medium."""
    return "low" if repairs_exhausted or INTEGRITY_FLAGS.intersection(flags or ()) else "medium"


def record_writing_attempt(progress, learner_id: str, assessment: dict, attempt_ref: str, *,
                           repairs_exhausted: bool = False) -> ScoreRecord:
    """UC-02: `assessment` is the WritingAssessment dump of a completed attempt."""
    flags = list(assessment.get("flags") or [])
    criteria = {c["criterion"]: float(c["band"]) for c in assessment["criteria"]}
    return progress.record_score(
        learner_id=learner_id, skill="writing", uc="uc02", attempt_ref=attempt_ref,
        task=assessment["task_type"], ai_band=float(assessment["overall_band"]),
        criteria=criteria, flags=flags,
        confidence=writing_confidence(flags, repairs_exhausted),
        weaknesses=writing_weaknesses(assessment.get("corrections")))


def speaking_weaknesses(assessment: dict, answers=()) -> list[str]:
    """speaking.* codes: short Part 1 answers (objects with .part/.text), then the weakest
    assessed criteria."""
    codes: list[str] = []
    part1 = [len(str(answer.text).split()) for answer in answers if answer.part == 1]
    if part1 and sum(part1) / len(part1) < SHORT_PART1_WORDS:
        codes.append("speaking.short_part1")
    bands = {c["criterion"]: c.get("band") for c in assessment.get("criteria", [])
             if c.get("criterion") in SPEAKING_CRITERION_CODES and c.get("band") is not None}
    for criterion, band in sorted(bands.items(), key=lambda item: item[1]):
        if band <= WEAK_BAND and len(codes) < MAX_SPEAKING_WEAKNESSES:
            codes.append(SPEAKING_CRITERION_CODES[criterion])
    return codes


def record_speaking_session(progress, learner_id: str, session) -> ScoreRecord | None:
    """UC-03: a completed session with an assessment (None when it has none yet)."""
    assessment = session.assessment
    if session.part != "completed" or not assessment:
        return None
    criteria = {name: None for name in SPEAKING_CRITERIA}
    criteria.update({c["criterion"]: c.get("band") for c in assessment["criteria"]
                     if c.get("band") is not None})
    return progress.record_score(
        learner_id=learner_id, skill="speaking", uc="uc03", attempt_ref=session.session_id,
        task=session.mode, ai_band=float(assessment["overall_band"]), criteria=criteria,
        flags=list(assessment.get("flags") or []), confidence=assessment.get("confidence"),
        weaknesses=speaking_weaknesses(assessment, session.answers))


def panel_ai_band(result) -> float:
    """Final overall, or (escalated) the provisional mean of the two examiners."""
    if result.final_overall is not None:
        return float(result.final_overall)
    overall = [e.overall_band for e in result.examiners]
    return round_half(sum(overall) / len(overall))


def panel_criteria(result) -> dict[str, float]:
    if result.final_bands:
        return {k: float(v) for k, v in result.final_bands.items()}
    keys = result.examiners[0].criteria_bands if result.examiners else {}
    return {key: round_half(sum(e.criteria_bands[key] for e in result.examiners)
                            / len(result.examiners)) for key in keys}


def record_panel_result(progress, learner_id: str, result) -> ScoreRecord | None:
    """UC-07: consensus / moderated / escalated runs (a failed run has no score)."""
    if result.status == "failed" or not result.examiners:
        return None
    escalated = result.status == "escalated_to_teacher"
    confidence = "low" if escalated else ("medium" if result.moderator_called else "high")
    corrections = [c for e in result.examiners for c in e.assessment.get("corrections", [])]
    return progress.record_score(
        learner_id=learner_id, skill="writing", uc="uc07", attempt_ref=result.run_id,
        task=result.task_type, ai_band=panel_ai_band(result), criteria=panel_criteria(result),
        flags=list(result.flags), confidence=confidence, escalated=escalated,
        weaknesses=writing_weaknesses(corrections))
