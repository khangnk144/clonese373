"""Glue between the routes and the gradebook: record a finished result, mask a learner view.

No-op when there is no gradebook to write to: auth off and no ProgressStore injected (tests,
single-user runs). A recording failure is logged and traced, never raised to the learner."""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from fastapi import Request

from agent.progress.hooks import record_panel_result
from agent.progress.models import ScoreRecord
from agent.trace import Trace
from api.auth import auth_on, register_owner

log = logging.getLogger("uvicorn.error")


def progress_of(request: Request):
    """The app's ProgressStore, or None when scores are not recorded in this run mode."""
    state = request.app.state
    if auth_on(request) or getattr(state, "progress_explicit", False):
        return state.progress
    return None


def record_safely(request: Request, trace_dir: Path | None, trace_run_id: str | None, record_fn,
                  *args, **kwargs) -> ScoreRecord | None:
    """`record_fn(progress, *args, **kwargs)`; any exception is logged and traced (metadata)."""
    progress = progress_of(request)
    if progress is None:
        return None
    try:
        return record_fn(progress, *args, **kwargs)
    except Exception as error:  # noqa: BLE001 - must never fail the learner request
        log.exception("recording the score failed")
        if trace_run_id:
            try:
                Trace(trace_dir, run_id=trace_run_id).emit(
                    "score_record_failed", error_type=type(error).__name__)
            except Exception:  # noqa: BLE001
                log.exception("tracing the score recording failure failed")
        return None


def find_record(request: Request, uc: str, attempt_ref: str, skill: str | None = None
                ) -> ScoreRecord | None:
    """The stored score of an attempt for masking; None when absent or unreadable."""
    progress = progress_of(request)
    if progress is None:
        return None
    try:
        return progress.find_one(uc, attempt_ref, skill=skill)
    except Exception:  # noqa: BLE001
        log.exception("reading the score record failed")
        return None


# ---- UC-07: request-scoped owner and score hooks -----------------------------------------
# PanelService calls `owner_hook(run_id)` / `on_result(result)` on the request's own thread but
# knows nothing about who asked. The route sets this variable around `service.run(...)`.
PANEL_REQUEST: ContextVar = ContextVar("panel_request", default=None)


@contextmanager
def panel_request(request: Request, principal):
    token = PANEL_REQUEST.set((request, principal))
    try:
        yield
    finally:
        PANEL_REQUEST.reset(token)


def make_panel_hooks(trace_dir: Path | None = None) -> dict:
    """{"on_result", "owner_hook"} for PanelService; no-ops outside a `panel_request`."""

    def owner_hook(run_id: str) -> None:
        current = PANEL_REQUEST.get()
        if current:
            try:
                register_owner(current[0], "panel_run", run_id, current[1])
            except Exception:  # noqa: BLE001 - the route registers the owner again afterwards
                log.exception("registering the panel run owner failed")

    def on_result(result) -> None:
        current = PANEL_REQUEST.get()
        if current:
            record_safely(current[0], trace_dir, result.run_id, record_panel_result,
                          current[1].user_id, result)

    return {"on_result": on_result, "owner_hook": owner_hook}
