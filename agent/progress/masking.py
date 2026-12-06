"""What a learner may see of a stored score: the band, where it came from, and a label.

A pending or rejected record never exposes its band to a learner; teacher views skip masking."""

from agent.progress.models import ScoreRecord
from agent.progress.review_rules import band_source, visible_band

MASK_LABELS = {
    "ai_estimate": "AI ước lượng",
    "teacher_approved": "Giáo viên đã duyệt",
    "teacher_adjusted": "Giáo viên đã sửa điểm",
    "pending_review": "Đang chờ giáo viên duyệt",
    "rejected": "Giáo viên đã từ chối điểm AI",
}


def mask_band(record: ScoreRecord) -> dict:
    """{"band": float | None, "band_source": str, "label": str} for a learner-facing view."""
    source = band_source(record)
    return {"band": visible_band(record), "band_source": source, "label": MASK_LABELS[source]}
