"""Graph state (persisted by the LangGraph checkpointer) and the per-request runtime context.

State holds only JSON-like values. Nodes always return new objects, never mutate state in place."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypedDict

from agent.trace import Trace

SUGGESTED_DURATION_SECONDS = 2100
OPEN_PHASES = ("reading", "listening", "writing", "speaking")
CLOSED_PHASES = ("completed", "cancelled")


class PlacementState(TypedDict, total=False):
    meta: dict  # attempt_id, run_id, learner_id, started_at, bank_version
    content: dict  # frozen bank snapshot for this attempt (pool with keys, stimuli, W, S)
    phase: str
    sections: dict[str, str]
    cluster: dict | None  # open R/L cluster: skill, index, level, item_ids, served
    clusters: list[dict]  # ClusterRecord dicts, in order
    used: list[str]  # R/L item ids already selected (never reused)
    rl_presented: int
    answers: dict[str, dict]  # R/L item_id -> {"skipped": bool, "correct": bool}
    current: str | None  # item awaiting the learner (R/L question or Speaking question)
    speaking_index: int
    speaking_answers: list[str | None]  # None = skipped
    writing: dict | None  # {"text", "words"}; None = not submitted or blank
    action: dict | None  # the human input that resumed the last gate
    estimates: dict  # skill -> {"placement": SkillPlacement dict, "step": "done"|"skipped"}
    envelope: dict | None


@dataclass
class PlacementContext:
    """Run-scoped dependencies, never checkpointed."""
    trace: Trace
    clock: Callable[[], float]
    model: Any = None  # only set for finalize, when a Writing/Speaking estimate is needed


def pool_item(state: PlacementState, item_id: str) -> dict:
    for skill_items in state["content"]["pool"].values():
        for item in skill_items:
            if item["item_id"] == item_id:
                return item
    raise KeyError(item_id)


def speaking_item_id(state: PlacementState, index: int) -> str:
    return f"{state['content']['speaking']['set_id']}:p1:{index + 1}"


def skill_records(state: PlacementState, skill: str) -> list[dict]:
    return [r for r in state.get("clusters", []) if r["skill"] == skill]


def initial_state(attempt_id: str, run_id: str, learner_id: str, now: float, version: str,
                  content: dict) -> PlacementState:
    return {
        "meta": {"attempt_id": attempt_id, "run_id": run_id, "learner_id": learner_id,
                 "started_at": now, "bank_version": version},
        "content": content, "phase": "reading",
        "sections": {"reading": "in_progress", "listening": "not_started",
                     "writing": "not_started", "speaking": "not_started"},
        "cluster": None, "clusters": [], "used": [], "rl_presented": 0, "answers": {},
        "current": None, "speaking_index": 0, "speaking_answers": [], "writing": None,
        "action": None, "estimates": {}, "envelope": None}
