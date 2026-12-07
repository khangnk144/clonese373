"""Finalize graph nodes: Writing/Speaking estimates (LLM), then PlacementResult by code.

Expected failures never raise out of a node: they become an `error` envelope and the graph
routes back to the finalize gate, so the learner can retry with every answer kept."""

from langgraph.runtime import Runtime
from pydantic import ValidationError

from agent.placement.assemble import build_envelope, error_envelope
from agent.placement.estimator import EstimatorError, estimate_speaking, estimate_writing
from agent.placement.state import PlacementContext, PlacementState
from agent.provider import ModelError


def estimate_skills(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    ctx, content = runtime.context, state["content"]
    estimates = dict(state.get("estimates") or {})  # a retry keeps estimates already made
    runs = {
        "writing": lambda: estimate_writing(ctx.model, ctx.trace, content["writing"]["prompt"],
                                            state.get("writing")),
        "speaking": lambda: estimate_speaking(ctx.model, ctx.trace,
                                              content["speaking"]["questions"],
                                              state["speaking_answers"]),
    }
    for skill, run in runs.items():
        if skill in estimates:
            continue
        try:
            estimates[skill] = run()
        except (EstimatorError, ModelError) as error:
            code = "estimator_failed" if isinstance(error, EstimatorError) else "model_error"
            ctx.trace.emit("run_failed", error_type=type(error).__name__, step=f"estimate_{skill}",
                           recoverable=True)
            return {"estimates": estimates, "envelope": error_envelope(
                state, estimates, code, str(error)[:300], f"estimate_{skill}", ctx.clock())}
    return {"estimates": estimates, "envelope": None}


def after_estimates(state: PlacementState) -> str:
    return "failed" if state.get("envelope") else "estimated"


def assemble_result(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    ctx = runtime.context
    try:
        envelope = build_envelope(state, state["estimates"], ctx.clock())
    except ValidationError:
        ctx.trace.emit("run_failed", error_type="ValidationError", step="validate_result",
                       recoverable=True)
        return {"envelope": error_envelope(
            state, state["estimates"], "result_invalid",
            "Kết quả không qua kiểm tra schema cuối. Bài làm đã lưu; có thể thử lại.",
            "validate_result", ctx.clock())}
    ctx.trace.emit("result_validated", status=envelope["status"])
    ctx.trace.emit("run_completed", status=envelope["status"],
                   items_answered=envelope["result"]["items_answered"],
                   overall_estimate=envelope["result"]["overall_estimate"])
    return {"envelope": envelope, "phase": "completed"}


def after_assemble(state: PlacementState) -> str:
    return "validated" if state["phase"] == "completed" else "failed"
