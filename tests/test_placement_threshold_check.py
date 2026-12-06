"""The eval's direct threshold check reads accuracy from trace rows, independent of the policy code."""

from evals.placement_metrics import threshold_violations


def row(level, accuracy, raw, decision=None, nxt=None):
    decision = decision or raw
    return {"event": "cluster_decided", "cluster_id": f"reading-{level}", "prior_difficulty": level,
            "accuracy": accuracy, "raw_decision": raw, "decision": decision,
            "next_difficulty": nxt}


def test_rows_that_follow_the_thresholds_pass():
    rows = [row("mid", 0.8, "up", nxt="high"), row("high", 1.0, "up", nxt="high"),  # clamped
            row("mid", 0.4, "down", nxt="low"), row("low", 0.0, "down", nxt="low"),
            row("mid", 0.6, "stay", nxt="mid"), row("mid", 0.75, "up", "stop"),
            row("mid", None, "stay", "stop"), {"event": "node_completed"}]
    assert threshold_violations(rows) == []


def test_rows_that_break_the_thresholds_are_reported():
    rows = [row("mid", 0.8, "stay", nxt="mid"), row("mid", 0.4, "stay", nxt="mid"),
            row("mid", 0.6, "up", nxt="high"), row("mid", 0.8, "up", nxt="mid"),
            row("high", 0.2, "down", nxt="high")]
    assert len(threshold_violations(rows)) == 5
