import pytest

from agent.progress.models import NewScore, ScoreRecord
from agent.progress.review_rules import band_label, band_source, needs_review, visible_band


def new(**kw):
    base = {"skill": "writing", "ai_band": 6.0, "flags": [], "confidence": "high",
            "escalated": False}
    return NewScore(**{**base, **kw})


def rec(status, ai=6.0, teacher=None):
    return ScoreRecord(record_id="r", learner_id="l", skill="writing", uc="uc02",
                       attempt_ref="a", ai_band=ai, review_status=status, teacher_band=teacher,
                       created_at=1.0)


def test_no_reason_for_ordinary_score():
    assert needs_review(new(), 6.0) is None
    assert needs_review(new(), None) is None


@pytest.mark.parametrize("skill", ["reading", "listening"])
def test_code_scored_skills_never_need_review(skill):
    assert needs_review(new(skill=skill, escalated=True, confidence="low", ai_band=9.0), 1.0) \
        is None


def test_priority_order():
    everything = new(escalated=True, flags=["off_topic"], confidence="low", ai_band=8.0)
    assert needs_review(everything, 5.0) == "moderator_escalated"
    assert needs_review(new(flags=["off_topic"], confidence="low", ai_band=8.0), 5.0) \
        == "integrity_flag"
    assert needs_review(new(confidence="low", ai_band=8.0), 5.0) == "jump_vs_previous"
    assert needs_review(new(confidence="low"), 6.0) == "low_confidence"


@pytest.mark.parametrize("flag", ["off_topic", "possible_plagiarism", "injection_detected"])
def test_integrity_flags(flag):
    assert needs_review(new(flags=[flag]), None) == "integrity_flag"
    assert needs_review(new(flags=["too_short"]), None) is None


def test_jump_threshold_is_one_band_either_direction():
    assert needs_review(new(ai_band=7.0), 6.0) == "jump_vs_previous"
    assert needs_review(new(ai_band=5.0), 6.0) == "jump_vs_previous"
    assert needs_review(new(ai_band=6.5), 6.0) is None


def test_visible_band_and_source():
    table = {
        "not_required": (6.0, "ai_estimate"), "approved": (6.0, "teacher_approved"),
        "adjusted": (5.5, "teacher_adjusted"), "pending": (None, "pending_review"),
        "rejected": (None, "rejected"),
    }
    for status, (band, source) in table.items():
        record = rec(status, teacher=5.5 if status == "adjusted" else None)
        assert visible_band(record) == band and band_source(record) == source
        assert band_label(record)
