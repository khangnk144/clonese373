"""Gradebook hooks: record finished scores and mask scores still waiting for a teacher.

UC-01 / UC-09 (record_placement, mask_placement, ExamGradebook) and UC-02 / UC-03 / UC-07
(record_writing_attempt, record_speaking_session, record_panel_result). Pure code, no HTTP.
Everything is best effort for the caller: a failing gradebook is logged and never fails or blocks
the learner's request. Nothing here reads or stores learner text, only bands, skills, flags,
weakness codes and attempt ids."""

import logging
import math

from agent.placement.scoring import NO_ESTIMATE_RANGE, band_range
from agent.progress.masking import mask_band
from agent.progress.models import INTEGRITY_FLAGS, ScoreRecord
from agent.writing.checks import compute_writing_band

log = logging.getLogger(__name__)

PENDING_LABEL = "Đang chờ giáo viên duyệt"
EXAM_ACTIVITY = {"reading": "reading_practice", "listening": "listening_practice",
                 "writing": "writing_practice", "speaking": "speaking_practice"}
LOCAL_LEARNER = "local"


def _safe(what, run, default=None):
    try:
        return run()
    except Exception:  # noqa: BLE001 - the gradebook must never break the learner's request
        log.exception("gradebook hook failed: %s", what)
        return default


def _record_once(progress, *, uc, attempt_ref, skill, task, learner_id, ai_band, confidence=None,
                 activity=None, criteria=None) -> ScoreRecord | None:
    """record_score + one activity, only the first time this attempt/skill is recorded."""
    known = progress.find(uc, attempt_ref, skill=skill, task=task)
    record = progress.record_score(
        learner_id=learner_id, skill=skill, uc=uc, attempt_ref=attempt_ref, task=task,
        ai_band=ai_band, confidence=confidence, criteria=criteria)
    if not known and activity:
        progress.record_activity(learner_id, activity)
    return record


# ---- UC-01 ------------------------------------------------------------------------------
def record_placement(progress, learner_id, attempt_id, envelope) -> list[ScoreRecord]:
    """One record per skill with a band (null bands are skipped). Idempotent per attempt."""
    result = (envelope or {}).get("result")
    if progress is None or not result or envelope.get("status") not in ("ready", "incomplete"):
        return []
    records = []
    for skill in result["skills"]:
        if skill.get("band_estimate") is None:
            continue
        record = _safe("record_placement", lambda skill=skill: _record_once(
            progress, uc="uc01", attempt_ref=attempt_id, skill=skill["skill"], task=None,
            learner_id=learner_id, ai_band=skill["band_estimate"],
            confidence=skill.get("confidence")))
        if record:
            records.append(record)
    return records


def mask_placement(progress, attempt_id, envelope):
    """Copy of a result envelope where Writing/Speaking estimates that still wait for a teacher
    show no number; `overall_estimate` stays null until every band is visible."""
    result = (envelope or {}).get("result")
    if progress is None or not result:
        return envelope
    records = _safe("mask_placement", lambda: {
        r.skill: r for r in progress.find("uc01", attempt_id)}, {})
    changed = False
    skills = []
    for skill in result["skills"]:
        record = records.get(skill["skill"])
        shown = mask_band(record) if record else None
        if shown and skill["band_estimate"] is not None:
            if shown["band"] is None:  # pending or rejected: no number
                changed = True
                skill = {**skill, "band_estimate": None, "band_range": list(NO_ESTIMATE_RANGE),
                         "band_source": shown["band_source"], "band_label": shown["label"]}
            elif shown["band"] != skill["band_estimate"]:  # teacher adjusted the band
                changed = True
                skill = {**skill, "band_estimate": shown["band"],
                         "band_range": band_range(shown["band"], skill["confidence"]),
                         "band_source": shown["band_source"], "band_label": shown["label"]}
        skills.append(skill)
    if not changed:
        return envelope
    bands = [s["band_estimate"] for s in skills]
    overall = None if None in bands else compute_writing_band(bands)
    return {**envelope, "result": {**result, "skills": skills, "overall_estimate": overall}}


# ---- UC-09 ------------------------------------------------------------------------------
class ExamGradebook:
    """UC-09 gradebook bridge. `progress_getter()` returns the ProgressStore (or None);
    `owner_of(exam_id)` returns the learner id of the exam (None = unknown)."""

    def __init__(self, progress_getter, owner_of):
        self.progress_getter, self.owner_of = progress_getter, owner_of

    def _progress(self):
        return _safe("progress store", self.progress_getter)

    def record_section(self, exam_id, skill, band, tasks=None):
        """Called when a section score exists (R/L at submit; W/S once graded, also by the
        recovery loop, which has no request or principal). `tasks` (Writing per-task results)
        become the record's criteria so the teacher sees why the section has its band."""
        progress = self._progress()
        if progress is None or band is None:
            return None
        learner = _safe("exam owner", lambda: self.owner_of(exam_id))
        if not learner:
            log.warning("gradebook: exam has no known owner; score not recorded")
            return None
        return _safe("record_section", lambda: _record_once(
            progress, uc="uc09", attempt_ref=exam_id, skill=skill, task="section",
            learner_id=learner, ai_band=band, activity=EXAM_ACTIVITY[skill],
            criteria=exam_task_criteria(tasks)))

    def mask_view(self, exam_id, view):
        """Learner-facing view: a Writing/Speaking score whose record is pending (or rejected) is
        shown as "Đang chờ giáo viên duyệt" with no number, and `overall` stays null until all four
        bands are visible. Adds `score_status` (source and label per scored skill)."""
        from agent.mock_exam import overall_of  # local import: mock_exam does not know hooks

        progress = self._progress()
        scores = view.get("scores") or {}
        if progress is None or not scores:
            return view
        def load():
            return {r.skill: r for r in progress.find("uc09", exam_id, task="section")}

        records = _safe("mask_view", load, {})
        tasks = view.get("task_scores") or {}
        for skill, band in scores.items():
            if skill not in records:
                # The grader stores the score a moment before the hook records it (or the hook
                # failed): record now, so a score awaiting review is never shown by accident.
                self.record_section(exam_id, skill, band, tasks.get(skill))
        records = _safe("mask_view", load, {})
        if not records:
            return view
        shown, status = dict(scores), {}
        for skill, band in scores.items():
            record = records.get(skill)
            if record is None:
                continue
            masked = mask_band(record)
            status[skill] = {"band_source": masked["band_source"], "label": masked["label"]}
            shown[skill] = masked["band"] if masked["band"] is not None else None
        overall = overall_of(shown) if all(
            shown.get(s) is not None for s in ("reading", "listening", "writing", "speaking")
        ) else None
        # A hidden section hides its task bands too (an unknown record hides them as well).
        shown_tasks = {skill: items if shown.get(skill) is not None else hide_task_bands(items)
                       for skill, items in tasks.items()}
        return {**view, "scores": shown, "overall": overall, "score_status": status,
                "task_scores": shown_tasks}

    def hidden_trace(self, exam_id) -> bool:
        """True while a Writing/Speaking band of this exam is hidden from the learner (its
        trace rows then carry no band values)."""
        progress = self._progress()
        if progress is None:
            return False
        records = _safe("hidden_trace", lambda: progress.find("uc09", exam_id, task="section"), [])
        return any(mask_band(r)["band"] is None for r in records)


def exam_task_criteria(tasks) -> dict | None:
    """Writing per-task bands and word counts for the uc09 record: {"task1": 8.5,
    "task1_words": 170, "task2": 0.0, "task2_words": 0}. Zero words = left empty."""
    if not tasks:
        return None
    criteria = {}
    for task in tasks:
        criteria[f"task{task['task']}"] = float(task["band"])
        criteria[f"task{task['task']}_words"] = task["words"]
    return criteria


def hide_task_bands(tasks):
    """Copy of per-task results without any band (overall or criterion); text stays."""
    return [{**task, "band": None,
             "criteria": [{**c, "band": None} for c in task.get("criteria", [])]}
            for task in tasks or []]


def exam_gradebook_for(app_state) -> ExamGradebook:
    """Bridge over `app.state` (progress, auth, auth_required). With auth off the learner is
    "local"; with auth on it is the exam owner recorded when the exam was started."""

    def owner_of(exam_id):
        if getattr(app_state, "auth_required", False):
            return app_state.auth.owner_of("mock_exam", exam_id)
        return LOCAL_LEARNER

    return ExamGradebook(lambda: getattr(app_state, "progress", None), owner_of)


# ---- UC-02 / UC-03 / UC-07 -------------------------------------------------------------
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
