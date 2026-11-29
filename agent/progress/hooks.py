"""Gradebook hooks for UC-01 and UC-09: record scores, mask scores still waiting for a teacher.

Everything here is best effort: a failing gradebook is logged and never fails or blocks the
learner's request. Nothing here stores learner text, only bands, skills and attempt ids."""

import logging

from agent.progress.masking import mask_band
from agent.placement.scoring import NO_ESTIMATE_RANGE, band_range
from agent.progress.models import ScoreRecord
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
                 activity=None) -> ScoreRecord | None:
    """record_score + one activity, only the first time this attempt/skill is recorded."""
    known = progress.find(uc, attempt_ref, skill=skill, task=task)
    record = progress.record_score(
        learner_id=learner_id, skill=skill, uc=uc, attempt_ref=attempt_ref, task=task,
        ai_band=ai_band, confidence=confidence)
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

    def record_section(self, exam_id, skill, band):
        """Called when a section score exists (R/L at submit; W/S once graded, also by the
        recovery loop, which has no request or principal)."""
        progress = self._progress()
        if progress is None or band is None:
            return None
        learner = _safe("exam owner", lambda: self.owner_of(exam_id))
        if not learner:
            log.warning("gradebook: exam has no known owner; score not recorded")
            return None
        return _safe("record_section", lambda: _record_once(
            progress, uc="uc09", attempt_ref=exam_id, skill=skill, task="section",
            learner_id=learner, ai_band=band, activity=EXAM_ACTIVITY[skill]))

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
        for skill, band in scores.items():
            if skill not in records:
                # The grader stores the score a moment before the hook records it (or the hook
                # failed): record now, so a score awaiting review is never shown by accident.
                self.record_section(exam_id, skill, band)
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
        return {**view, "scores": shown, "overall": overall, "score_status": status}


def exam_gradebook_for(app_state) -> ExamGradebook:
    """Bridge over `app.state` (progress, auth, auth_required). With auth off the learner is
    "local"; with auth on it is the exam owner recorded when the exam was started."""

    def owner_of(exam_id):
        if getattr(app_state, "auth_required", False):
            return app_state.auth.owner_of("mock_exam", exam_id)
        return LOCAL_LEARNER

    return ExamGradebook(lambda: getattr(app_state, "progress", None), owner_of)
