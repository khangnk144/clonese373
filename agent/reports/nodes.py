"""Node bodies of the UC-10 workflow as pure functions over (state, ctx).

`ctx` is a ReportContext (progress, store, auth, model, trace, clock). Nodes never import
langgraph, so they are unit-tested without it; agent/reports/workflow.py only wires them and
adds the `interrupt()` calls. Traces carry ids, statuses and counts, never learner text.

  collect -> check_reviews -> review_gate* -> compose -> validate -> publish_gate* -> publish
  (* = interrupt). Empty week -> finish_empty. Validation keeps failing -> fail."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, TypedDict

from agent.reports.collect import collect_week
from agent.reports.compose import compose_report
from agent.reports.validator import validate_report
from agent.reports.weeks import week_bounds
from agent.trace import Trace

MAX_COMPOSE_RUNS = 3  # the first compose plus at most two repairs after a failed validation


class ReportState(TypedDict, total=False):
    meta: dict  # report_id, run_id, learner_id, class_id, week_start, requested_by
    phase: str
    week_summary: dict  # has_data, records, pending_ids at collect time
    pending_ids: list[str]
    report: dict | None
    compose_runs: int
    validation: dict
    action: dict | None
    refusal: str | None
    status: str


@dataclass
class ReportContext:
    """Run-scoped dependencies, never checkpointed."""

    trace: Trace
    clock: Callable[[], float]
    progress: Any
    store: Any
    auth: Any = None
    model: Any = None
    catalog: dict | None = None
    compose: Callable = field(default=compose_report)


def initial_state(report_id: str, run_id: str, learner_id: str, class_id: str | None,
                  week_start: str, requested_by: str) -> ReportState:
    return {"meta": {"report_id": report_id, "run_id": run_id, "learner_id": learner_id,
                     "class_id": class_id, "week_start": week_start,
                     "requested_by": requested_by},
            "phase": "started", "compose_runs": 0, "pending_ids": [], "report": None,
            "refusal": None, "action": None, "status": "processing"}


def pending_ids_now(state: ReportState, ctx: ReportContext) -> list[str]:
    """Writing/Speaking scores of this learner's week that still wait for the teacher."""
    meta = state["meta"]
    start, end = week_bounds(date.fromisoformat(meta["week_start"]))
    return [r.record_id for r in ctx.progress.list_records(meta["learner_id"], until=end)
            if start <= r.created_at < end and r.review_status == "pending"]


# ---- nodes ---------------------------------------------------------------------------
def collect(state: ReportState, ctx: ReportContext) -> dict:
    meta = state["meta"]
    data = collect_week(ctx.progress, meta["learner_id"], date.fromisoformat(meta["week_start"]),
                        catalog=ctx.catalog)
    summary = {"has_data": data.has_data, "records": len(data.this_week),
               "pending_ids": [p.record_id for p in data.pending]}
    ctx.trace.emit("data_collected", records=summary["records"], pending=len(data.pending),
                   has_data=data.has_data)
    return {"phase": "collected", "week_summary": summary}


def check_reviews(state: ReportState, ctx: ReportContext) -> dict:
    pending = list(state["week_summary"]["pending_ids"])
    ctx.trace.emit("reviews_checked", pending=len(pending))
    return {"phase": "checked", "pending_ids": pending}


def after_check(state: ReportState) -> str:
    if state["pending_ids"]:
        return "review_gate"
    return "compose" if state["week_summary"]["has_data"] else "finish_empty"


def review_gate_open(state: ReportState, ctx: ReportContext) -> dict:
    """Runs before the interrupt (and again on resume, so it only writes idempotent status)."""
    pending = pending_ids_now(state, ctx)
    ctx.store.set_status(state["meta"]["report_id"], "awaiting_review",
                         info={"pending_ids": pending})
    return {"await": "review", "pending_ids": pending}


def review_gate_resumed(state: ReportState, ctx: ReportContext, action: dict) -> dict:
    still = pending_ids_now(state, ctx)
    ctx.trace.emit("human_input", gate="review_gate", action=action.get("type"),
                   pending=len(still))
    return {"action": action, "pending_ids": still,
            "phase": "reviewed" if not still else "awaiting_review"}


def after_review_gate(state: ReportState) -> str:
    return "review_gate" if state["pending_ids"] else "compose"


def compose(state: ReportState, ctx: ReportContext) -> dict:
    """Re-reads the numbers: reviews changed the visible bands since `collect`."""
    meta = state["meta"]
    week = date.fromisoformat(meta["week_start"])
    data = collect_week(ctx.progress, meta["learner_id"], week, catalog=ctx.catalog)
    learner = ctx.auth.get_user(meta["learner_id"]) if ctx.auth else None
    report, info = ctx.compose(
        data, report_id=meta["report_id"], run_id=meta["run_id"], now=ctx.clock(),
        class_id=meta["class_id"], learner_name=learner.display_name if learner else None,
        model=ctx.model, trace=ctx.trace)
    ctx.trace.emit("report_composed", status=report.status, suggestion_source=info["source"],
                   reason=info["reason"], model_calls=info["model_calls"],
                   repairs=info["repairs"], pending=report.pending_count)
    return {"phase": "composed", "report": report.model_dump(mode="json"),
            "compose_runs": state.get("compose_runs", 0) + 1,
            "pending_ids": [p.record_id for p in data.pending]}


def after_compose(state: ReportState) -> str:
    if state["pending_ids"]:  # something new arrived while the report was being built
        return "review_gate"
    return "finish_empty" if state["report"]["status"] == "empty_week" else "validate"


def _validation(result) -> dict:
    return {"ok": result.ok, "numbers_checked": result.numbers_checked,
            "bands_shown": result.bands_shown, "bands_labelled": result.bands_labelled,
            "mismatches": [m.model_dump(mode="json") for m in result.mismatches[:10]]}


def validate(state: ReportState, ctx: ReportContext) -> dict:
    result = validate_report(state["report"], ctx.progress, catalog=ctx.catalog)
    summary = _validation(result)
    ctx.trace.emit("report_validated", ok=result.ok, numbers_checked=result.numbers_checked,
                   mismatches=len(result.mismatches), attempt=state["compose_runs"])
    if result.ok:
        ctx.store.set_status(state["meta"]["report_id"], "ready", payload=state["report"],
                             info={"validation": {k: v for k, v in summary.items()
                                                  if k != "mismatches"}})
        return {"phase": "validated", "validation": summary, "status": "ready"}
    return {"phase": "validation_failed", "validation": summary}


def after_validate(state: ReportState) -> str:
    if state["validation"]["ok"]:
        return "publish_gate"
    return "compose" if state["compose_runs"] < MAX_COMPOSE_RUNS else "fail"


def publish_gate_open(state: ReportState, ctx: ReportContext) -> dict:
    return {"await": "publish", "report_id": state["meta"]["report_id"]}


def publish_gate_resumed(state: ReportState, ctx: ReportContext, action: dict) -> dict:
    ctx.trace.emit("human_input", gate="publish_gate", action=action.get("type"))
    return {"action": action, "phase": "publish_requested"}


def after_publish_gate(state: ReportState) -> str:
    return "publish" if (state.get("action") or {}).get("type") == "publish" else "publish_gate"


def publish(state: ReportState, ctx: ReportContext) -> dict:
    """The last guard: refuses while anything is pending, re-validates against the database."""
    meta = state["meta"]
    pending = pending_ids_now(state, ctx)
    if pending:
        ctx.trace.emit("publish_refused", reason="pending_review", pending=len(pending))
        return {"phase": "publish_refused", "refusal": "pending_review",
                "pending_ids": pending}
    result = validate_report(state["report"], ctx.progress, catalog=ctx.catalog)
    if not result.ok:
        ctx.trace.emit("publish_refused", reason="stale_report", mismatches=len(result.mismatches))
        return {"phase": "publish_refused", "refusal": "stale_report", "pending_ids": [],
                "validation": _validation(result)}
    by = (state.get("action") or {}).get("actor_id") or meta["requested_by"]
    ctx.store.mark_published(meta["report_id"], by)
    ctx.trace.emit("report_published", report_id=meta["report_id"], actor_id=by)
    return {"phase": "published", "status": "published", "refusal": None}


def after_publish(state: ReportState) -> str:
    if state.get("refusal") is None:
        return "end"
    if state["pending_ids"]:
        return "review_gate"
    return "compose" if state["compose_runs"] < MAX_COMPOSE_RUNS else "fail"


def finish_empty(state: ReportState, ctx: ReportContext) -> dict:
    report = state.get("report")
    if report is None:
        meta = state["meta"]
        data = collect_week(ctx.progress, meta["learner_id"],
                            date.fromisoformat(meta["week_start"]), catalog=ctx.catalog)
        learner = ctx.auth.get_user(meta["learner_id"]) if ctx.auth else None
        built, _ = ctx.compose(
            data, report_id=meta["report_id"], run_id=meta["run_id"], now=ctx.clock(),
            class_id=meta["class_id"],
            learner_name=learner.display_name if learner else None, model=None, trace=ctx.trace)
        report = built.model_dump(mode="json")
    ctx.store.set_status(state["meta"]["report_id"], "empty_week", payload=report,
                         info={"pending_ids": []})
    return {"phase": "empty_week", "status": "empty_week", "report": report}


def fail(state: ReportState, ctx: ReportContext) -> dict:
    mismatches = [m["field"] for m in state.get("validation", {}).get("mismatches", [])]
    ctx.store.set_status(state["meta"]["report_id"], "failed",
                         info={"mismatches": mismatches, "compose_runs": state["compose_runs"]})
    ctx.trace.emit("report_failed", compose_runs=state["compose_runs"],
                   mismatches=len(mismatches))
    return {"phase": "failed", "status": "failed"}


NODES = {"collect": collect, "check_reviews": check_reviews, "compose": compose,
         "validate": validate, "publish": publish, "finish_empty": finish_empty, "fail": fail}
