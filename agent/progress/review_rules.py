"""Which scores a teacher must look at, and which band a learner may see. Pure code."""

from agent.progress.models import (
    BAND_SOURCE_LABELS,
    INTEGRITY_FLAGS,
    JUMP_THRESHOLD,
    REVIEWED_SKILLS,
    NewScore,
    ScoreRecord,
)

_SOURCES = {"not_required": "ai_estimate", "approved": "teacher_approved",
            "adjusted": "teacher_adjusted", "pending": "pending_review", "rejected": "rejected"}


def needs_review(new: NewScore, previous_visible: float | None) -> str | None:
    """Reason a writing/speaking score goes to teacher review, else None.

    Priority: escalated -> integrity flag -> jump of >= 1.0 band against the learner's previous
    visible band in the same skill -> low confidence."""
    if new.skill not in REVIEWED_SKILLS:
        return None
    if new.escalated:
        return "moderator_escalated"
    if INTEGRITY_FLAGS.intersection(new.flags):
        return "integrity_flag"
    if previous_visible is not None and abs(new.ai_band - previous_visible) >= JUMP_THRESHOLD:
        return "jump_vs_previous"
    if new.confidence == "low":
        return "low_confidence"
    return None


def visible_band(record: ScoreRecord) -> float | None:
    """Band a learner may see: adjusted -> teacher band; approved/not_required -> AI band;
    pending/rejected -> nothing."""
    if record.review_status == "adjusted":
        return record.teacher_band
    if record.review_status in ("approved", "not_required"):
        return record.ai_band
    return None


def band_source(record: ScoreRecord) -> str:
    return _SOURCES[record.review_status]


def band_label(record: ScoreRecord) -> str:
    return BAND_SOURCE_LABELS[band_source(record)]
