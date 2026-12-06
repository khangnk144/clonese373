"""Endpoint UC-07 (hội đồng chấm hai giám khảo + moderator). Không có logic chấm ở đây:
chỉ gọi PanelService/PanelStore. Luật lệch điểm, moderator, chuyển giáo viên: agent/panel/."""

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.auth.models import Principal
from agent.auth.policy import can_view_learner
from agent.config import ROOT
from agent.panel.storage import RunDeleted, RunNotFound
from agent.progress.hooks import record_panel_result
from agent.progress.view_masking import band_hidden, mask_panel_view, mask_trace_rows
from agent.writing.models import MAX_ESSAY_CHARS
from api.auth import (
    audit,
    audit_denied,
    auth_on,
    check_owner,
    current_principal,
    learner_principal,
    register_owner,
)
from api.lookup import HEX32
from api.progress_hooks import find_record, panel_request, record_safely
from api.writing_routes import item_view

log = logging.getLogger("uvicorn.error")
NOT_FOUND = "Không tìm thấy lượt chấm hội đồng này."
ATTEMPT_NOT_FOUND = "Không tìm thấy bài viết UC-02 để chấm lại bằng hội đồng."
ATTEMPT_HELD = "Bài này đang chờ giáo viên duyệt điểm nên chưa chấm lại bằng hội đồng được."


class ConfigError(RuntimeError):
    """Model credentials/config missing: the API cannot reach the agent."""


class RunBody(BaseModel):
    item_id: str | None = Field(default=None, max_length=100)
    # Early size guard only (slack for surrounding whitespace); validate_essay is the authority.
    essay: str | None = Field(default=None, max_length=MAX_ESSAY_CHARS + 1000)
    from_attempt_id: str | None = Field(default=None, max_length=64)


def run_view(run) -> dict:
    """PanelRun dump whose bank_item is the learner view (no answer hints)."""
    data = run.model_dump()
    data["bank_item"] = item_view(run.bank_item)
    return data


def build_router(store_factory, service_factory, writing_store_factory,
                 trace_dir: Path | None = None):
    """Factories build lazily so importing the app opens no database."""
    router = APIRouter(prefix="/api/panel")

    def err(status, detail, **extra):
        return JSONResponse({"detail": detail, **extra}, status_code=status)

    def resolve_input(body: RunBody, request: Request, principal: Principal):
        """(item_id, essay) from the body, or from a UC-02 attempt; a (status, detail) on error.
        Re-grading someone else's attempt answers like a missing one (and is audited)."""
        if not body.from_attempt_id:
            if body.item_id is None or body.essay is None:
                return None, (400, "Cần item_id và essay, hoặc from_attempt_id.")
            return (body.item_id, body.essay), None
        if not HEX32.fullmatch(body.from_attempt_id):
            return None, (404, ATTEMPT_NOT_FOUND)
        try:
            attempt = writing_store_factory().get(body.from_attempt_id)
        except ValueError:
            return None, (404, ATTEMPT_NOT_FOUND)
        if not check_owner(request, "writing_attempt", body.from_attempt_id, principal):
            return None, (404, ATTEMPT_NOT_FOUND)
        if body.item_id not in (None, attempt.item_id) or body.essay not in (None, attempt.essay):
            return None, (400, "from_attempt_id không đi cùng item_id/essay khác với bài đó.")
        # A fresh panel score for an essay whose UC-02 band is held would leak it before review.
        if band_hidden(find_record(request, "uc02", body.from_attempt_id)):
            return None, (409, ATTEMPT_HELD)
        return (attempt.item_id, attempt.essay), None

    def failure(exc, events):
        if isinstance(exc, RunNotFound):
            return err(404, NOT_FOUND)
        if isinstance(exc, RunDeleted):
            return err(409, str(exc))
        if not any(e["event"] == "panel_failed" for e in events):
            # Refused before the run started: bad essay / unknown item.
            if isinstance(exc, ValueError):
                return err(400, str(exc))
            log.exception("unexpected panel failure")
            return err(500, "Lỗi nội bộ của máy chủ.")
        run_id = events[0]["run_id"]
        try:
            run = store_factory().get(run_id)
        except ValueError:
            return err(409, "Lượt chấm đã bị xóa trong lúc chạy.")
        # run.error is the service's already-sanitised message (no essay text).
        return err(502, run.error or "Hội đồng chấm thất bại; bài đã lưu.", run=run_view(run),
                   events=events)

    def load(run_id):
        if not HEX32.fullmatch(run_id):
            return None
        try:
            return store_factory().get(run_id)
        except ValueError:
            return None

    def viewer(request: Request, run_id: str, principal: Principal):
        """The run when the caller may see it, else None (404; audited when it exists).
        Owner learner: allowed, bands masked while the score awaits review. Teacher of the
        owner's class: read-only, unmasked. Everyone else: refused."""
        run = load(run_id)
        if run is None:
            return None, False
        if not auth_on(request):
            return run, False
        auth = request.app.state.auth
        owner = auth.owner_of("panel_run", run_id)
        if principal.role == "teacher":
            if owner and can_view_learner(principal, owner, auth):
                audit(request, principal, "view_attempt", target_learner_id=owner,
                      resource_kind="panel_run", resource_id=run_id)
                return run, True
            audit_denied(request, principal, "panel_run", run_id, "other_class")
            return None, False
        if not check_owner(request, "panel_run", run_id, principal):
            return None, False
        return run, False

    def learner_run_view(request: Request, run):
        return mask_panel_view(run_view(run), find_record(request, "uc07", run.run_id))

    @router.post("/runs")
    def create_run(body: RunBody, request: Request,
                   principal: Principal = Depends(learner_principal)):
        resolved, problem = resolve_input(body, request, principal)
        if problem:
            return err(*problem)
        item_id, essay = resolved
        events = []
        try:
            service = service_factory()
        except ConfigError as exc:
            return err(503, str(exc))
        except Exception:  # noqa: BLE001 - HTTP boundary: never leak internals
            log.exception("cannot build the panel service")
            return err(500, "Lỗi nội bộ của máy chủ.")
        try:
            service.index.ensure_compatible(service.embedder.name, service.embedder.dim)
        except RuntimeError as exc:
            return err(400, str(exc))  # the message carries the bootstrap command
        try:
            with panel_request(request, principal):
                run = service.run(item_id, essay, events.append, body.from_attempt_id)
        except Exception as exc:  # noqa: BLE001 - HTTP boundary: map every failure to JSON
            run_id = next((e.get("run_id") for e in events if e.get("run_id")), None)
            if run_id:
                register_owner(request, "panel_run", run_id, principal)
            return failure(exc, events)
        # Idempotent safety net for services built without the hooks (injected in tests).
        register_owner(request, "panel_run", run.run_id, principal)
        if run.result is not None:
            record_safely(request, trace_dir, run.run_id, record_panel_result,
                          principal.user_id, run.result)
        record = find_record(request, "uc07", run.run_id)
        return JSONResponse({"run": mask_panel_view(run_view(run), record),
                             "events": mask_trace_rows(events, record)}, status_code=201)

    @router.get("/runs/{run_id}")
    def get_run(run_id: str, request: Request,
                principal: Principal = Depends(current_principal)):
        run, as_teacher = viewer(request, run_id, principal)
        if run is None:
            return err(404, NOT_FOUND)
        return run_view(run) if as_teacher else learner_run_view(request, run)

    @router.get("/runs/{run_id}/trace")
    def run_trace(run_id: str, request: Request,
                  principal: Principal = Depends(current_principal)):
        run, as_teacher = viewer(request, run_id, principal)
        if run is None:
            return err(404, NOT_FOUND)
        path = (trace_dir or ROOT / "runtime" / "traces") / f"{run_id}.jsonl"
        if not path.exists():
            return []
        rows = sorted((json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                       if line.strip()), key=lambda row: row["timestamp"])
        return rows if as_teacher else mask_trace_rows(rows, find_record(request, "uc07", run_id))

    return router
