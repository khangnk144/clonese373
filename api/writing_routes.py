"""Endpoint UC-02 (chấm Writing). Không có logic chấm ở đây: chỉ gọi WritingService/WritingStore.

Một lượt chấm cho mỗi bài tại một thời điểm do `WritingService._claim` bảo đảm (assess và retry
dùng chung); route không thêm khóa thứ hai. Claim nằm trong tiến trình: chạy một worker uvicorn."""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from agent.auth.models import Principal
from agent.progress.hooks import record_writing_attempt
from agent.progress.view_masking import HIDDEN_RECORD, mask_attempt_view, mask_trace_rows
from agent.srs.intake import writing_lexis_candidates
from agent.writing.bank import load_writing_bank
from agent.writing.models import MAX_ESSAY_CHARS
from agent.writing.service import AttemptBusy
from agent.writing.storage import AttemptDeleted, AttemptNotFound
from api.auth import check_owner, forget_owner, learner_principal, register_owner
from api.lookup import HEX32, read_trace
from api.progress_hooks import find_record, record_safely
from api.views import verification_status

log = logging.getLogger("uvicorn.error")
NOT_FOUND = "Không tìm thấy bài viết local này."
ITEM_FIELDS = ("item_id", "task_type", "question_type", "topic", "target_band", "prompt",
               "charts", "data_note", "min_words", "time_minutes", "source", "license")


class ConfigError(RuntimeError):
    """Model credentials/config missing: the API cannot reach the agent."""


class AttemptBody(BaseModel):
    item_id: str = Field(max_length=100)
    # Early size guard only (slack for surrounding whitespace); validate_essay is the authority.
    essay: str = Field(max_length=MAX_ESSAY_CHARS + 1000)


def item_view(item: dict) -> dict:
    """Learner view of a bank item: never key_features / topic_keywords / required_parts."""
    view = {key: item[key] for key in ITEM_FIELDS if key in item}
    view["verification"] = verification_status(item)
    return view


def attempt_view(attempt) -> dict:
    """WritingAttempt dump whose bank_item is the learner view (no answer hints)."""
    data = attempt.model_dump()
    data["bank_item"] = item_view(attempt.bank_item)
    return data


def build_router(store_factory, service_factory, trace_dir: Path | None = None):
    """`store_factory()` / `service_factory()` build lazily so importing the app opens no DB."""
    router = APIRouter(prefix="/api/writing")

    def err(status, detail, **extra):
        return JSONResponse({"detail": detail, **extra}, status_code=status)

    def preflight(service):
        """Missing, corrupt or stale descriptor index -> 400 before anything is saved."""
        try:
            service.index.ensure_compatible(service.embedder.name, service.embedder.dim)
        except RuntimeError as exc:
            return err(400, str(exc))  # the message carries the bootstrap command
        return None

    def run_step(run, attempt_id=None, status=201, own=None, done=None):
        """Run one assessment step; `events` holds only this request's trace events.
        `own(attempt_id)` registers the owner as soon as an attempt exists (also when it failed).
        `done(attempt)` returns the learner view of a finished attempt (records its score)."""
        events = []
        try:
            service = service_factory()
        except ConfigError as exc:
            return err(503, str(exc))
        except Exception:  # noqa: BLE001 - HTTP boundary: never leak internals
            log.exception("cannot build the Writing service")
            return err(500, "Lỗi nội bộ của máy chủ.")
        blocked = preflight(service)
        if blocked:
            return blocked
        try:
            attempt = run(service, events.append)
        except Exception as exc:  # noqa: BLE001 - HTTP boundary: map every failure to JSON
            return failure(exc, events, attempt_id, own)
        if own:
            own(attempt.attempt_id)
        view = done(attempt) if done else attempt_view(attempt)
        if ((view.get("assessment") or {}).get("band_review") or {}).get("band_hidden"):
            events = mask_trace_rows(events, HIDDEN_RECORD)
        return JSONResponse({"attempt": view, "events": events}, status_code=status)

    def failure(exc, events, attempt_id, own=None):
        if isinstance(exc, AttemptNotFound):  # deleted between the route's load and the service
            return err(404, NOT_FOUND)
        if isinstance(exc, (AttemptDeleted, AttemptBusy)):
            return err(409, str(exc))
        if not any(e["event"] == "run_failed" for e in events):
            # Refused before any run started: bad essay / unknown item / completed / busy.
            if isinstance(exc, ValueError):
                return err(400, str(exc))
            return err(500, "Lỗi nội bộ của máy chủ.")
        attempt_id = attempt_id or next(
            (e["arguments"]["attempt_id"] for e in events if e.get("tool") == "save_attempt"), None)
        if not attempt_id:
            return err(500, "Lỗi nội bộ của máy chủ.")
        if own:
            own(attempt_id)
        try:
            attempt = store_factory().get(attempt_id)
        except ValueError:
            return err(409, "Bài viết đã bị xóa trong lúc chấm.")
        # attempt.error is the service's already-sanitised message (no essay text).
        return err(502, attempt.error or "Lượt chấm thất bại; bài đã lưu, hãy thử lại.",
                   attempt=attempt_view(attempt), events=events)

    def load(attempt_id, request=None, principal=None):
        """The attempt, or None when missing or (auth on) owned by someone else."""
        if not HEX32.fullmatch(attempt_id):
            return None
        try:
            attempt = store_factory().get(attempt_id)
        except ValueError:
            return None
        if request is not None and not check_owner(request, "writing_attempt", attempt_id,
                                                   principal):
            return None
        return attempt

    def finished_view(request, principal):
        """Record the score of a completed attempt (gradebook), then mask the band the learner
        may not see yet (pending teacher review)."""
        def done(attempt):
            view = attempt_view(attempt)
            if attempt.status == "completed" and attempt.assessment:
                record_safely(request, trace_dir, attempt.run_ids[-1] if attempt.run_ids else None,
                              record_writing_attempt, principal.user_id, attempt.assessment,
                              attempt.attempt_id)
                view = mask_attempt_view(view, find_record(request, "uc02", attempt.attempt_id))
            return view

        return done

    @router.get("/bank")
    def bank():
        try:
            return [item_view(item) for item in load_writing_bank()]
        except ValueError as exc:
            return err(500, str(exc))

    @router.post("/attempts")
    def create_attempt(body: AttemptBody, request: Request,
                       principal: Principal = Depends(learner_principal)):
        def own(attempt_id):
            register_owner(request, "writing_attempt", attempt_id, principal)

        return run_step(lambda svc, cb: svc.assess(body.item_id, body.essay, cb), own=own,
                        done=finished_view(request, principal))

    @router.get("/attempts/{attempt_id}")
    def get_attempt(attempt_id: str, request: Request,
                    principal: Principal = Depends(learner_principal)):
        attempt = load(attempt_id, request, principal)
        if not attempt:
            return err(404, NOT_FOUND)
        return mask_attempt_view(attempt_view(attempt), find_record(request, "uc02", attempt_id))

    @router.get("/attempts/{attempt_id}/lexis-candidates")
    def lexis_candidates(attempt_id: str, request: Request,
                         principal: Principal = Depends(learner_principal)):
        """UC-06 intake: lexis corrections of the learner's own attempt. Text goes in the
        response only (never in a trace)."""
        attempt = load(attempt_id, request, principal)
        if not attempt:
            return err(404, NOT_FOUND)
        corrections = (attempt.assessment or {}).get("corrections")
        return {"attempt_id": attempt_id,
                "candidates": writing_lexis_candidates(corrections, attempt.essay)}

    @router.post("/attempts/{attempt_id}/retry")
    def retry_attempt(attempt_id: str, request: Request,
                      principal: Principal = Depends(learner_principal)):
        if not load(attempt_id, request, principal):
            return err(404, NOT_FOUND)
        return run_step(lambda svc, cb: svc.retry(attempt_id, cb), attempt_id, 200,
                        done=finished_view(request, principal))

    @router.get("/attempts/{attempt_id}/trace")
    def attempt_trace(attempt_id: str, request: Request,
                      principal: Principal = Depends(learner_principal)):
        attempt = load(attempt_id, request, principal)
        if not attempt:
            return err(404, NOT_FOUND)
        return mask_trace_rows(read_trace(attempt, trace_dir),
                               find_record(request, "uc02", attempt_id))

    @router.delete("/attempts/{attempt_id}", status_code=204)
    def delete_attempt(attempt_id: str, request: Request,
                       principal: Principal = Depends(learner_principal)):
        # A run in flight notices the deletion at its next save and stops (AttemptDeleted).
        if not load(attempt_id, request, principal):
            return err(404, NOT_FOUND)
        store_factory().delete(attempt_id)
        forget_owner(request, "writing_attempt", attempt_id)
        return Response(status_code=204)

    return router
