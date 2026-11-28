import pytest

from agent.progress.masking import mask_band
from agent.progress.models import ScoreRecord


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
def test_mask_band(status, tb, band, source):
    out = mask_band(_rec(status, tb))
    assert out["band"] == band and out["band_source"] == source and out["label"]


def test_pending_label_text():
    assert mask_band(_rec("pending"))["label"] == "Đang chờ giáo viên duyệt"
