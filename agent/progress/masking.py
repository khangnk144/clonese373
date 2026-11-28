"""Learner-facing masking of a gradebook band. Pure code (no I/O)."""

from agent.progress.models import ScoreRecord
from agent.progress.review_rules import band_label, band_source, visible_band


def mask_band(record: ScoreRecord) -> dict:
    """What a learner may see for one record.

    Returns {"band": float | None, "band_source": str, "label": str}. A pending or rejected
    record has band None (no number); the label says why."""
    return {
        "band": visible_band(record),
        "band_source": band_source(record),
        "label": band_label(record),
    }
