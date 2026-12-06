"""Accuracy metric for the simulated profiles (acceptance: >= 70% of pairs within +/-1.0 band).

Headline = Reading/Listening pairs only (real code engine). Offline Writing/Speaking bands are
scripted, so they are counted separately as plumbing checks, never as accuracy."""

from agent.placement.policy import decide, submitted_early
from evals.placement_fixtures import FULL_COUNTS

OBJECTIVE = ("reading", "listening")


def cluster_decisions(rows):
    return [r for r in rows if r["event"] == "cluster_decided"]


def replays_policy(rows) -> bool:
    """Every traced cluster decision equals the policy re-run on the traced counts."""
    used = {(s, lv): 0 for s in ("reading", "listening") for lv in FULL_COUNTS}
    previous = {}
    for r in cluster_decisions(rows):
        used[(r["skill"], r["prior_difficulty"])] += 5  # a cluster reserves 5 items when opened
        if r["stop_reason"] == "learner_submitted":
            expected = submitted_early(r["correct"], r["considered"])
        else:
            expected = decide(
                level=r["prior_difficulty"], prev_level=previous.get(r["skill"]),
                cluster_index=r["cluster_index"], correct=r["correct"],
                considered=r["considered"], rl_presented=r["rl_presented_total"],
                unused_at={lv: n - used[(r["skill"], lv)] for lv, n in FULL_COUNTS.items()})
        if {k: r[k] for k in expected} != expected:
            return False
        previous[r["skill"]] = r["prior_difficulty"]
    return True


def threshold_violations(rows) -> list[str]:
    """Checks the spec thresholds straight from the traced accuracy, without the policy code:
    accuracy >= 0.75 -> up, <= 0.40 -> down, else stay; a continuing cluster moves one level
    (clamped at low/high). Returns the cluster ids that break it."""
    order = ("low", "mid", "high")
    bad = []
    for r in cluster_decisions(rows):
        accuracy = r["accuracy"]
        if accuracy is None:
            expected = "stay"
        else:
            expected = "up" if accuracy >= 0.75 else "down" if accuracy <= 0.40 else "stay"
        step = {"up": 1, "down": -1, "stay": 0}[expected]
        level = order[max(0, min(2, order.index(r["prior_difficulty"]) + step))]
        if r["raw_decision"] != expected or (r["decision"] != "stop" and (
                r["decision"] != expected or r["next_difficulty"] != level)):
            bad.append(r["cluster_id"])
    return bad


def profile_metrics(runs: list[tuple[dict, dict]]) -> dict:
    """runs = [(profile, envelope)]. A pair counts only when a reference exists; a reference
    with a null estimate is a miss; a skipped skill without a reference is excluded."""
    by_skill = {s: {"pairs": 0, "within_1": 0} for s in OBJECTIVE}
    excluded, ws_pairs = [], 0
    for profile, envelope in runs:
        estimates = {s["skill"]: s["band_estimate"] for s in envelope["result"]["skills"]}
        for skill, reference in profile["reference"].items():
            if reference is None:
                reason = "skipped_no_reference" if estimates[skill] is None else "no_reference"
                excluded.append({"profile": profile["profile_id"], "skill": skill,
                                 "reason": reason})
            elif skill in OBJECTIVE:
                band = estimates[skill]
                by_skill[skill]["pairs"] += 1
                by_skill[skill]["within_1"] += band is not None and abs(band - reference) <= 1.0
            else:
                ws_pairs += 1
    pairs = sum(v["pairs"] for v in by_skill.values())
    within = sum(v["within_1"] for v in by_skill.values())
    for values in by_skill.values():
        values["rate"] = round(values["within_1"] / values["pairs"], 3) if values["pairs"] else None
    return {
        "rl_pairs": pairs, "rl_within_1": within,
        "rl_rate": round(within / pairs, 3) if pairs else None, "by_skill": by_skill,
        "ws_pairs_scripted": ws_pairs, "ws_plumbing_only": True, "excluded": excluded,
        "labels_confirmed": all(p["label_meta"]["reviewer"] for p, _ in runs),
        "learner_model": "logistic, slope 1.5, centres low 4.5 / mid 5.75 / high 7.0",
    }
