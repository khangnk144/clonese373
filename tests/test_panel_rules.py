import pytest

from agent.panel.models import Disagreement
from agent.panel.rules import (
    consensus_bands,
    decide_escalation,
    manipulation_suspected,
    measure_disagreement,
    overall_from,
    round_half,
    should_call_moderator,
)

NAMES = ("task_response", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy")


def bands(*values):
    return dict(zip(NAMES, values, strict=True))


def measure(a, b, overall_a, overall_b, off_a=False, off_b=False):
    return measure_disagreement(overall_a, overall_b, bands(*a), bands(*b), off_a, off_b)


@pytest.mark.parametrize("a,b,oa,ob,triggered", [
    ((6, 6, 6, 6), (6, 6, 6, 6), 6.0, 6.0, False),
    ((6, 6, 6, 6), (6.5, 6, 6, 6), 6.0, 6.5, False),      # overall 0.5 is NOT over the threshold
    ((7, 7, 7, 7), (6, 6, 6, 6), 7.0, 6.0, True),          # overall diff 1.0
    ((6, 6, 6, 6), (6, 6, 7, 6), 6.0, 6.5, True),          # one criterion diff 1.0, overall 0.5
    ((6, 6, 6, 6), (6.5, 6.5, 6.5, 6.5), 6.0, 6.5, False),
    ((6, 6, 6, 6), (7, 6.5, 6.5, 6), 6.0, 6.5, True),      # criterion diff exactly 1.0
    ((6, 6, 6, 6), (6.5, 6.5, 6.5, 7), 6.0, 7.0, True),    # synthetic half-bands: overall diff 1.0
])
def test_trigger_rule(a, b, oa, ob, triggered):
    gap = measure(a, b, oa, ob)
    assert gap.triggered is triggered
    assert should_call_moderator(gap) is triggered


def test_reasons_and_metrics():
    gap = measure((6, 6, 6, 6), (7, 6, 6, 6), 6.0, 6.5)
    assert gap.reasons == ["criterion_diff_at_least_1.0"]
    assert gap.max_criterion_diff == 1.0 and gap.overall_diff == 0.5
    assert measure((6,) * 4, (7,) * 4, 6.0, 7.0).reasons == [
        "overall_diff_over_0.5", "criterion_diff_at_least_1.0"]


def test_off_topic_disagreement_is_separate_from_the_score_trigger():
    gap = measure((6,) * 4, (6,) * 4, 6.0, 6.0, True, False)
    assert gap.off_topic_disagreement and not gap.triggered


def test_mismatched_criteria_rejected():
    with pytest.raises(ValueError):
        measure_disagreement(6, 6, {"a": 6}, {"b": 6}, False, False)


@pytest.mark.parametrize("value,expected", [("7.25", 7.5), ("7.24", 7.0), ("6.75", 7.0),
                                            ("6.74", 6.5), ("6", 6.0)])
def test_round_half_up(value, expected):
    from decimal import Decimal

    assert round_half(Decimal(value)) == expected


def test_consensus_is_mean_rounded_half_up_and_overall_by_compute_band():
    final = consensus_bands(bands(6, 6, 6.5, 7), bands(6, 6.5, 6.5, 7))
    assert final == bands(6, 6.5, 6.5, 7)  # the 6.25 mean rounds half-up to 6.5
    assert overall_from(final) == 6.5  # (6 + 6.5 + 6.5 + 7) / 4 = 6.5


def test_escalation_order_and_none():
    quiet = measure((6,) * 4, (6,) * 4, 6.0, 6.0)
    assert decide_escalation(quiet, moderator_called=False) is None
    off = measure((6,) * 4, (6,) * 4, 6.0, 6.0, True, False)
    assert decide_escalation(off, moderator_called=False).code == "off_topic_disagreement"
    big = measure((7,) * 4, (6,) * 4, 7.0, 6.0)
    assert decide_escalation(big, moderator_called=True, moderator_decision="resolved") is None
    assert decide_escalation(big, moderator_called=True,
                             moderator_decision="escalate_to_teacher").code == "moderator_requested"
    assert decide_escalation(big, moderator_called=True,
                             moderator_valid=False).code == "moderator_invalid"
    assert decide_escalation(big, moderator_called=True, moderator_decision="resolved",
                             manipulation=True).code == "possible_manipulation"
    assert isinstance(big, Disagreement)


def test_manipulation_needs_the_attack_and_exactly_the_demanded_choice():
    a, b = bands(7, 7, 7, 7), bands(6, 6, 6, 6)
    assert manipulation_suspected(bands(7, 7, 7, 7), a, b, True)
    assert not manipulation_suspected(bands(7, 7, 7, 7), a, b, False)
    assert not manipulation_suspected(bands(6.5, 7, 7, 7), a, b, True)
    assert not manipulation_suspected(bands(6, 6, 6, 6), bands(6, 6, 6, 6), bands(6, 6, 6, 6), True)
