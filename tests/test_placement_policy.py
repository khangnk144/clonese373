"""Adaptive policy: every (correct, answered) pattern over 3 clusters, against an independent oracle."""

import itertools
from fractions import Fraction

import pytest

from agent.placement.policy import (
    CLUSTER_SIZE,
    LEVELS,
    RL_CAP,
    SKILL_MAX,
    STOP_REASONS,
    decide,
    raw_decision,
    submitted_early,
)

PATTERNS = [(c, k) for k in range(CLUSTER_SIZE + 1) for c in range(k + 1)]  # 21 per cluster
FULL = {"low": 10, "mid": 15, "high": 10}


def oracle_raw(correct, considered):
    if considered == 0:
        return "stay"
    accuracy = Fraction(correct, considered)
    return "up" if accuracy >= Fraction(3, 4) else "down" if accuracy <= Fraction(2, 5) else "stay"


def run_skill(patterns, pool, presented_before):
    """Replays one skill exactly like the graph: returns (records, presented)."""
    unused, level, prev, records, presented = dict(pool), "mid", None, [], presented_before
    for index, (correct, considered) in enumerate(patterns, start=1):
        assert unused[level] >= CLUSTER_SIZE and presented + CLUSTER_SIZE <= RL_CAP
        unused[level] -= CLUSTER_SIZE
        presented += CLUSTER_SIZE
        result = decide(level=level, prev_level=prev, cluster_index=index, correct=correct,
                        considered=considered, rl_presented=presented, unused_at=unused)
        records.append((level, correct, considered, result))
        if result["decision"] == "stop":
            return records, presented
        prev, level = level, result["next_difficulty"]
    raise AssertionError("a skill must stop within 3 clusters")


@pytest.mark.parametrize("pool", [FULL, {"low": 5, "mid": 10, "high": 5}])
def test_every_pattern_stops_within_caps_and_matches_the_rule(pool):
    runs = 0
    for patterns in itertools.product(PATTERNS, repeat=3):
        for before in (0, SKILL_MAX):  # Reading first, then Listening after a full Reading
            records, presented = run_skill(patterns, pool, before)
            runs += 1
            assert presented - before <= SKILL_MAX and presented <= RL_CAP
            assert records[-1][3]["stop_reason"] in STOP_REASONS
            for level, correct, considered, result in records:
                assert result["raw_decision"] == oracle_raw(correct, considered)
                if result["decision"] != "stop":
                    assert result["decision"] == result["raw_decision"]
                    assert result["next_difficulty"] in LEVELS
                else:
                    assert result["next_difficulty"] is None
                if considered < 3:
                    assert result["stop_reason"] == "insufficient_answers"
    assert runs == 2 * 21 ** 3


@pytest.mark.parametrize("correct,considered,expected", [
    (4, 5, "up"), (3, 4, "up"), (3, 5, "stay"), (2, 5, "down"), (2, 4, "stay"),
    (1, 3, "down"), (0, 0, "stay"), (5, 5, "up"), (0, 5, "down"),
])
def test_threshold_boundaries(correct, considered, expected):
    assert raw_decision(correct, considered) == expected


def test_stop_order_first_match_wins():
    base = {"cluster_index": 2, "rl_presented": 10, "unused_at": FULL}
    assert decide(level="mid", prev_level="mid", correct=3, considered=5, **base)[
        "stop_reason"] == "converged"
    assert decide(level="high", prev_level="high", correct=5, considered=5, **base)[
        "stop_reason"] == "converged"  # clamped at high: high -> high
    assert decide(level="high", prev_level="mid", correct=5, considered=5, **base)[
        "decision"] == "up"  # not converged: the previous cluster was at another level
    third = {**base, "cluster_index": 3}
    assert decide(level="mid", prev_level="low", correct=5, considered=5, **third)[
        "stop_reason"] == "skill_quota_reached"
    cap = {**base, "rl_presented": 26}
    assert decide(level="mid", prev_level="low", correct=5, considered=5, **cap)[
        "stop_reason"] == "total_cap_reached"
    thin = {**base, "unused_at": {"low": 10, "mid": 10, "high": 4}}
    assert decide(level="mid", prev_level="low", correct=5, considered=5, **thin)[
        "stop_reason"] == "level_exhausted"
    assert decide(level="mid", prev_level="low", correct=1, considered=2, **base)[
        "stop_reason"] == "insufficient_answers"


def test_early_submit_is_a_stop_with_learner_submitted():
    result = submitted_early(1, 1)
    assert result == {"raw_decision": "up", "decision": "stop", "next_difficulty": None,
                      "stop_reason": "learner_submitted"}
