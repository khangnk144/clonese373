"""Reading/Listening graph nodes: open a cluster, serve, record + score by code, decide, close."""

from langgraph.runtime import Runtime

from agent.placement.policy import (
    CLUSTER_SIZE,
    LEVELS,
    RL_CAP,
    START_LEVEL,
    decide,
    submitted_early,
)
from agent.placement.result_models import ClusterRecord
from agent.placement.scoring import score_item
from agent.placement.state import PlacementContext, PlacementState, pool_item, skill_records

NEXT_PHASE = {"reading": "listening", "listening": "writing"}


def _unused(state: PlacementState, skill: str, level: str) -> list[str]:
    used = set(state["used"])
    return [i["item_id"] for i in state["content"]["pool"][skill]
            if i["difficulty"] == level and i["item_id"] not in used]


def _pick(state: PlacementState, skill: str, level: str, done: list[dict]) -> list[str]:
    """CLUSTER_SIZE unused items at `level`, taken passage/recording by passage/recording so the
    learner switches stimulus as little as possible. Order: the stimulus being worked on, then
    stimuli that can fill more of the cluster, then ones already seen in this skill; equal
    stimuli rotate per attempt so attempts do not all start on the same passage."""
    groups: dict[str, list[str]] = {}  # stimulus_id -> unused item ids at level, bank order
    for item_id in _unused(state, skill, level):
        groups.setdefault(pool_item(state, item_id)["stimulus_id"], []).append(item_id)
    served = [i for r in done for i in r["item_ids"]]
    seen = {pool_item(state, i)["stimulus_id"] for i in served}
    current = pool_item(state, served[-1])["stimulus_id"] if served else None
    offset, order = int(state["meta"]["attempt_id"][:8], 16), list(groups)
    ranked = sorted(order, key=lambda sid: (
        sid != current, -min(len(groups[sid]), CLUSTER_SIZE), sid not in seen,
        (order.index(sid) - offset) % len(order)))
    return [i for sid in ranked for i in groups[sid]][:CLUSTER_SIZE]


def open_cluster(state: PlacementState) -> dict:
    skill = state["phase"]
    done = skill_records(state, skill)
    level = done[-1]["next_difficulty"] if done else START_LEVEL
    items = _pick(state, skill, level, done)
    # The policy guarantees both; a violation is a code bug, never served to a learner.
    if len(items) < CLUSTER_SIZE or state["rl_presented"] + CLUSTER_SIZE > RL_CAP:
        raise RuntimeError("Placement invariant broken: cannot open a full cluster.")
    cluster = {"skill": skill, "index": len(done) + 1, "level": level, "item_ids": items,
               "served": 0}
    return {"cluster": cluster, "used": state["used"] + items}


def serve_item(state: PlacementState) -> dict:
    cluster = state["cluster"]
    return {"cluster": {**cluster, "served": cluster["served"] + 1},
            "current": cluster["item_ids"][cluster["served"]],
            "rl_presented": state["rl_presented"] + 1}


def record_answer(state: PlacementState) -> dict:
    """Scores the current item by code. A confirmed early submit marks it skipped (presented)."""
    action, item_id = state["action"], state["current"]
    if action["type"] == "submit" or action.get("skipped"):
        entry = {"skipped": True, "correct": False}
    else:
        entry = {"skipped": False, "correct": score_item(pool_item(state, item_id), action)}
    return {"answers": {**state["answers"], item_id: entry}, "current": None}


def after_record(state: PlacementState) -> str:
    if state["action"]["type"] == "submit":
        return "submitted"
    cluster = state["cluster"]
    return "next_item" if cluster["served"] < len(cluster["item_ids"]) else "cluster_full"


def score_cluster(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    cluster, ctx = state["cluster"], runtime.context
    served = cluster["item_ids"][:cluster["served"]]
    entries = [state["answers"][i] for i in served]
    considered = sum(not e["skipped"] for e in entries)
    correct = sum(e["correct"] for e in entries if not e["skipped"])
    rl_presented = state["rl_presented"]
    if state["action"]["type"] == "submit":
        decision = submitted_early(correct, considered)
    else:
        previous = skill_records(state, cluster["skill"])
        decision = decide(
            level=cluster["level"], prev_level=previous[-1]["prior_difficulty"] if previous else None,
            cluster_index=cluster["index"], correct=correct, considered=considered,
            rl_presented=rl_presented,
            unused_at={lv: len(_unused(state, cluster["skill"], lv)) for lv in LEVELS})
    record = ClusterRecord.model_validate({
        "cluster_id": f"{cluster['skill']}-{cluster['index']}", "skill": cluster["skill"],
        "cluster_index": cluster["index"], "item_ids": served,
        "prior_difficulty": cluster["level"], "correct": correct, "considered": considered,
        "skipped": len(served) - considered,
        "accuracy": round(correct / considered, 4) if considered else None, **decision,
        "rl_presented_total": rl_presented, "timestamp": ctx.clock()}).model_dump()
    ctx.trace.emit("cluster_decided", attempt_id=state["meta"]["attempt_id"],
                   **{k: v for k, v in record.items() if k != "timestamp"})
    return {"clusters": state["clusters"] + [record], "cluster": None}


def after_decision(state: PlacementState) -> str:
    """Routes on the policy decision: up / down / stay open the next cluster, stop ends the skill."""
    return state["clusters"][-1]["decision"]


def close_section(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    skill, trace = state["phase"], runtime.context.trace
    records = skill_records(state, skill)
    answered = sum(r["considered"] for r in records)
    skipped = sum(r["skipped"] for r in records)
    stop = records[-1]["stop_reason"]
    if stop == "learner_submitted":
        trace.emit("tool_completed", tool="submit_section",
                   arguments={"skill": skill, "confirmed": True},
                   result={"answered": answered, "skipped": skipped})
    trace.emit("section_completed", skill=skill, stop_reason=stop, answered=answered,
               skipped=skipped, presented=answered + skipped)
    nxt = NEXT_PHASE[skill]
    sections = {**state["sections"], skill: "completed" if answered else "skipped",
                nxt: "in_progress"}
    return {"phase": nxt, "sections": sections, "current": None}


def after_close(state: PlacementState) -> str:
    return state["phase"]
