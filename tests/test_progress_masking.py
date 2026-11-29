import pytest

from agent.progress.masking import MASK_LABELS, mask_band
from agent.progress.models import ScoreRecord


def rec(status, ai=6.0, teacher=None):
    return ScoreRecord(record_id="r", learner_id="l", skill="writing", uc="uc02",
                       attempt_ref="a", ai_band=ai, review_status=status, teacher_band=teacher,
                       created_at=1.0)


@pytest.mark.parametrize("status, band, source", [
    ("not_required", 6.0, "ai_estimate"),
    ("approved", 6.0, "teacher_approved"),
    ("adjusted", 5.5, "teacher_adjusted"),
    ("pending", None, "pending_review"),
    ("rejected", None, "rejected"),
])
def test_mask_band(status, band, source):
    masked = mask_band(rec(status, teacher=5.5 if status == "adjusted" else None))
    assert masked == {"band": band, "band_source": source, "label": MASK_LABELS[source]}


def _rec(status, teacher_band=None):
    return ScoreRecord(record_id="r", learner_id="l", skill="writing", uc="uc09",
                       attempt_ref="x", ai_band=6.5, review_status=status,
                       teacher_band=teacher_band, created_at=0.0)


@pytest.mark.parametrize("status,tb,band,source", [
    ("not_required", None, 6.5, "ai_estimate"),
    ("approved", None, 6.5, "teacher_approved"),
    ("adjusted", 5.5, 5.5, "teacher_adjusted"),
    ("pending", None, None, "pending_review"),
    ("rejected", None, None, "rejected"),
])
def test_mask_band_uc09(status, tb, band, source):
    out = mask_band(_rec(status, tb))
    assert out["band"] == band and out["band_source"] == source and out["label"]


def test_pending_label_text():
    assert mask_band(_rec("pending"))["label"] == "Đang chờ giáo viên duyệt"
