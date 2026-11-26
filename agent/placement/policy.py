"""Adaptive Reading/Listening policy: pure functions, integer arithmetic, no LLM.

After each cluster the accuracy decides up/down/stay; the stop checks run in a fixed order and the
first match wins. The graph's conditional edge routes on the `decision` returned here."""

LEVELS = ("low", "mid", "high")
START_LEVEL = "mid"
CLUSTER_SIZE = 5
MAX_CLUSTERS_PER_SKILL = 3
RL_CAP = 30  # Reading + Listening items presented (skips count)
SKILL_MAX = CLUSTER_SIZE * MAX_CLUSTERS_PER_SKILL
MIN_CONSIDERED = 3
UP_PERCENT = 75
DOWN_PERCENT = 40
STOP_REASONS = ("converged", "skill_quota_reached", "total_cap_reached", "level_exhausted",
                "insufficient_answers", "learner_submitted")


def raw_decision(correct: int, considered: int) -> str:
    """>= 75% up, <= 40% down, else stay. With nothing answered there is no evidence: stay."""
    if considered <= 0:
        return "stay"
    if correct * 100 >= UP_PERCENT * considered:
        return "up"
    if correct * 100 <= DOWN_PERCENT * considered:
        return "down"
    return "stay"


def shift(level: str, decision: str) -> str:
    index = LEVELS.index(level) + {"up": 1, "down": -1, "stay": 0}[decision]
    return LEVELS[max(0, min(len(LEVELS) - 1, index))]


def decide(*, level: str, prev_level: str | None, cluster_index: int, correct: int,
           considered: int, rl_presented: int, unused_at: dict[str, int]) -> dict:
    """Decision after a full cluster. `unused_at` = unused eligible items per level."""
    raw = raw_decision(correct, considered)
    nxt = shift(level, raw)
    if considered < MIN_CONSIDERED:
        reason = "insufficient_answers"
    elif cluster_index >= 2 and prev_level == level == nxt:
        reason = "converged"
    elif cluster_index >= MAX_CLUSTERS_PER_SKILL:
        reason = "skill_quota_reached"
    elif rl_presented + CLUSTER_SIZE > RL_CAP:
        reason = "total_cap_reached"
    elif unused_at.get(nxt, 0) < CLUSTER_SIZE:
        reason = "level_exhausted"
    else:
        reason = None
    if reason:
        return {"raw_decision": raw, "decision": "stop", "next_difficulty": None,
                "stop_reason": reason}
    return {"raw_decision": raw, "decision": raw, "next_difficulty": nxt, "stop_reason": None}


def submitted_early(correct: int, considered: int) -> dict:
    """Partial cluster closed by the learner's confirmed section submit."""
    return {"raw_decision": raw_decision(correct, considered), "decision": "stop",
            "next_difficulty": None, "stop_reason": "learner_submitted"}
