"""PlacementResult assembly by code (overall, items_answered, path, focus) and result envelopes."""

from agent.config import DISCLAIMER
from agent.placement.result_models import SKILLS, ClusterRecord, PlacementResult
from agent.placement.scoring import rl_estimate
from agent.placement.state import PlacementState, skill_records
from agent.writing.checks import compute_writing_band

STEPS = ("score_objective", "estimate_writing", "estimate_speaking", "validate_result")


MIN_COMPARED = 2  # a skill is "weaker" only next to at least one other measured skill


def focus_basis(skills: list[dict]) -> str:
    measured = sum(s["band_estimate"] is not None for s in skills)
    return "comparison" if measured >= MIN_COMPARED else "insufficient_evidence"


def recommended_focus(skills: list[dict]) -> list[str]:
    """The weakest measured skills, compared with each other. With fewer than two bands nothing
    can be compared, so the list names the skills still unmeasured ("complete these", in test
    order, at most 3 as the schema allows; `focus_basis = insufficient_evidence`; the client then
    shows neutral wording), never a claim that a skill is weak."""
    estimated = [s for s in skills if s["band_estimate"] is not None]
    if focus_basis(skills) == "insufficient_evidence":
        return [s["skill"] for s in skills if s["band_estimate"] is None][:3]
    lowest = min(s["band_estimate"] for s in estimated)
    weak = [s for s in estimated if s["band_estimate"] <= lowest + 0.5]
    weak.sort(key=lambda s: (s["band_estimate"], SKILLS.index(s["skill"])))
    return [s["skill"] for s in weak][:3]


def items_answered(state: PlacementState) -> int:
    objective = sum(not a["skipped"] for a in state.get("answers", {}).values())
    return objective + (1 if state.get("writing") else 0) + sum(
        1 for a in state.get("speaking_answers", []) if a)


def _steps(estimates: dict, failed: str | None = None) -> list[dict]:
    status = {"score_objective": "done"}
    for skill in ("writing", "speaking"):
        status[f"estimate_{skill}"] = estimates[skill]["step"] if skill in estimates else "pending"
    if failed:
        status[failed] = "failed"
    status.setdefault("validate_result", "pending")
    return [{"step": step, "status": status[step]} for step in STEPS]


def _shell(state: PlacementState, status: str) -> dict:
    meta = state["meta"]
    return {"attempt_id": meta["attempt_id"], "run_id": meta["run_id"], "status": status,
            "result": None, "adaptive_trace": [], "steps": [], "error": None,
            "finalized_at": None,
            "draft_items": bool(state["content"].get("draft_items", False))}


def processing_envelope(state: PlacementState) -> dict:
    """Not finalized yet, possibly mid-test: no `adaptive_trace` key at all (a forbidden key
    while the attempt is open)."""
    envelope = {**_shell(state, "processing"),
                "steps": [{"step": step, "status": "pending"} for step in STEPS]}
    del envelope["adaptive_trace"]
    return envelope


def error_envelope(state: PlacementState, estimates: dict, code: str, message: str,
                   failed_step: str, now: float) -> dict:
    return {**_shell(state, "error"), "steps": _steps(estimates, failed_step),
            "error": {"code": code, "message": message}, "finalized_at": now}


def build_envelope(state: PlacementState, estimates: dict, now: float) -> dict:
    """Raises pydantic ValidationError if the assembled result breaks the schema (a code bug)."""
    skills = [rl_estimate(s, skill_records(state, s)) for s in ("reading", "listening")]
    skills += [estimates["writing"]["placement"], estimates["speaking"]["placement"]]
    bands = [s["band_estimate"] for s in skills]
    records = skill_records(state, "reading") + skill_records(state, "listening")
    result = PlacementResult.model_validate({
        "skills": skills,
        "overall_estimate": None if None in bands else compute_writing_band(bands),
        "items_answered": items_answered(state),
        "path": [r["prior_difficulty"] for r in records],
        "recommended_focus": recommended_focus(skills),
        "focus_basis": focus_basis(skills),
        "disclaimer": DISCLAIMER,
    }).model_dump()
    trace = [ClusterRecord.model_validate(r).model_dump() for r in records]
    status = "ready" if result["overall_estimate"] is not None else "incomplete"
    steps = [{**s, "status": "done"} if s["step"] == "validate_result" else s
             for s in _steps(estimates)]
    return {**_shell(state, status), "result": result, "adaptive_trace": trace, "steps": steps,
            "finalized_at": now}
