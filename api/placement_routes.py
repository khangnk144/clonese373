"""Endpoint UC-01 (kiểm tra đầu vào). Không có logic bài kiểm tra ở đây: chỉ gọi PlacementService.

Hợp đồng HTTP: docs/uc01-placement.md."""

import logging
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, StrictBool, StrictInt

from agent.auth.models import Principal
from agent.placement.bank import AUDIO_ROUTE, BankUnavailable, audio_file
from agent.placement.request_checks import MESSAGES, PlacementError
from agent.progress.hooks import mask_placement, record_placement
from api.auth import (
    LEARNER_PATTERN,
    LOGIN_REQUIRED,
    TEACHER_NO_PRACTICE,
    _resolve,
    audit,
    auth_on,
    clear_placement_guest_cookie,
    learner_principal,
    new_placement_guest_id,
    placement_guest_id,
    register_owner,
    set_placement_guest_cookie,
)
from api.lookup import HEX32, read_trace
from api.srs_routes import LEARNER

log = logging.getLogger("uvicorn.error")
REQUEST_ID = r"^[A-Za-z0-9_-]{8,64}$"


class StartBody(BaseModel):
    request_id: str = Field(pattern=REQUEST_ID)


class AnswerBody(BaseModel):
    request_id: str = Field(pattern=REQUEST_ID)
    item_id: str = Field(max_length=200)
    choice: StrictInt | None = None
    text: str | None = Field(default=None, max_length=5000)  # early guard; service checks per type
    skipped: StrictBool | None = None


class SubmitBody(BaseModel):
    request_id: str = Field(pattern=REQUEST_ID)
    confirmed: StrictBool = False
    text: str | None = Field(default=None, max_length=20000)  # service enforces 3000


class CancelBody(BaseModel):
    request_id: str = Field(pattern=REQUEST_ID)
    confirmed: StrictBool = False


def build_router(service_factory):
    """`service_factory()` builds lazily so importing the app opens no placement database.
    Placement traces are read only from the service's own trace folder. The service already
    scopes every attempt to `learner_id`; with auth on that id is always the caller's."""
    router = APIRouter(prefix="/api/placement")

    def note_denied(request, principal, attempt_id):
        """Audit a 404 that was really "someone else's attempt" (auth on only)."""
        if not auth_on(request) or principal is None:  # a guest has no account to audit
            return
        try:
            row = service_factory().store.get(attempt_id)
        except Exception:  # noqa: BLE001 - auditing must never change the response
            return
        if row and row["learner_id"] != principal.user_id:
            audit(request, principal, "access_denied", target_learner_id=row["learner_id"],
                  resource_kind="placement_attempt", resource_id=attempt_id, outcome="denied",
                  reason="not_owner")

    def call(run, attempt_id: str | None = None, request=None, principal=None):
        if attempt_id is not None and not HEX32.fullmatch(attempt_id):
            return JSONResponse({"detail": MESSAGES["attempt_not_found"],
                                 "code": "attempt_not_found"}, status_code=404)
        try:
            return run(service_factory())
        except PlacementError as exc:
            if exc.code == "attempt_not_found" and attempt_id and request is not None:
                note_denied(request, principal, attempt_id)
            return JSONResponse(exc.body(), status_code=exc.status)
        except BankUnavailable as exc:
            payload = dict(exc.payload)
            return JSONResponse({"detail": payload.pop("detail"), "code": exc.code, **payload},
                                status_code=503)
        except Exception:  # noqa: BLE001 - HTTP boundary: never leak internals
            log.exception("placement request failed")
            return JSONResponse({"detail": "Lỗi nội bộ của máy chủ."}, status_code=500)

    def graded(request, principal, attempt_id, out):
        """Gradebook: one record per skill with a band (idempotent, best effort). Writing/Speaking
        estimates still waiting for a teacher are shown without a number."""
        if isinstance(out, JSONResponse) or not isinstance(out, dict):
            return out
        try:
            progress = request.app.state.progress
            record_placement(progress, principal.user_id, attempt_id, out)
            return mask_placement(progress, attempt_id, out)
        except Exception:  # noqa: BLE001 - never fail the learner's request over the gradebook
            log.exception("placement gradebook hook failed")
            return out

    def respond(result):
        status, body = result
        return JSONResponse(body, status_code=status)

    @router.get(AUDIO_ROUTE.removeprefix("/api/placement") + "{name}")
    def audio(name: str):
        """Read-only Listening audio from data/bank/audio: mp3 only, no other folder.
        Open to anyone (the one /api route outside the login gate besides health and login)."""
        path = audio_file(name)
        if path is None:
            return JSONResponse({"detail": "Không tìm thấy tệp audio."}, status_code=404)
        return FileResponse(path, media_type="audio/mpeg")

    def placement_actor(request: Request, learner_id: str | None = Query(None, pattern=LEARNER_PATTERN),
                        allow_new_guest: bool = False) -> tuple[Principal | None, str, bool]:
        if not auth_on(request):
            return None, learner_id or "local", False
        principal = _resolve(request)
        if principal is not None:
            if principal.role != "learner":
                raise HTTPException(status_code=403, detail=TEACHER_NO_PRACTICE)
            if learner_id is not None and learner_id != principal.user_id:
                audit(request, principal, "access_denied", target_learner_id=learner_id,
                      resource_kind="learner_scope", resource_id=learner_id, outcome="denied",
                      reason="learner_id_mismatch")
                raise HTTPException(status_code=403, detail="Bạn chỉ được truy cập dữ liệu của chính mình.")
            return principal, principal.user_id, False
        guest = placement_guest_id(request)
        if guest is not None:
            if learner_id is not None and learner_id != guest:
                raise HTTPException(status_code=403, detail="Bạn chỉ được truy cập dữ liệu của chính mình.")
            return None, guest, False
        if allow_new_guest:
            if learner_id is not None:
                raise HTTPException(status_code=403, detail="Bạn chỉ được truy cập dữ liệu của chính mình.")
            return None, new_placement_guest_id(), True
        raise HTTPException(status_code=401, detail=LOGIN_REQUIRED)

    def claim_guest_attempt(request: Request, principal: Principal, attempt_id: str) -> bool:
        if not auth_on(request) or not HEX32.fullmatch(attempt_id):
            return False
        guest = placement_guest_id(request)
        if not guest:
            return False
        svc = service_factory()
        row = svc.store.get(attempt_id)
        if row and row["learner_id"] == guest:
            if svc.store.transfer_owner(attempt_id, guest, principal.user_id):
                register_owner(request, "placement_attempt", attempt_id, principal)
                return True
        return False

    @router.post("/attempts")
    def start(body: StartBody, request: Request,
              learner_id: str | None = Query(None, pattern=LEARNER_PATTERN)):
        principal, actor_id, is_new_guest = placement_actor(request, learner_id, allow_new_guest=True)

        def begin(svc):
            status, payload = svc.start(actor_id, body.request_id)
            if status in (200, 201) and isinstance(payload, dict) and payload.get("attempt_id"):
                if principal is not None:
                    register_owner(request, "placement_attempt", payload["attempt_id"], principal)
            res = JSONResponse(payload, status_code=status)
            if is_new_guest and status in (200, 201):
                set_placement_guest_cookie(res, actor_id)
            return res

        return call(begin)

    @router.get("/attempts/{attempt_id}")
    def get_state(attempt_id: str, request: Request,
                  learner_id: str | None = Query(None, pattern=LEARNER_PATTERN)):
        principal, actor_id, _ = placement_actor(request, learner_id)
        return call(lambda svc: svc.get(actor_id, attempt_id), attempt_id, request, principal)

    @router.post("/attempts/{attempt_id}/answer")
    def answer(attempt_id: str, body: AnswerBody, request: Request,
               learner_id: str | None = Query(None, pattern=LEARNER_PATTERN)):
        principal, actor_id, _ = placement_actor(request, learner_id)
        data = body.model_dump(exclude_none=True)
        return call(lambda svc: respond(svc.answer(actor_id, attempt_id, data)), attempt_id,
                    request, principal)

    @router.post("/attempts/{attempt_id}/sections/{skill}/submit")
    def submit(attempt_id: str, skill: Literal["reading", "listening", "writing", "speaking"],
               body: SubmitBody, request: Request,
               learner_id: str | None = Query(None, pattern=LEARNER_PATTERN)):
        principal, actor_id, _ = placement_actor(request, learner_id)
        data = body.model_dump(exclude_none=True)
        return call(lambda svc: respond(svc.submit(actor_id, attempt_id, skill, data)),
                    attempt_id, request, principal)

    @router.post("/attempts/{attempt_id}/finalize")
    def finalize(attempt_id: str, request: Request, response: Response,
                 learner_id: str = LEARNER, principal: Principal = Depends(learner_principal)):
        claimed = claim_guest_attempt(request, principal, attempt_id)
        out = call(lambda svc: svc.finalize(learner_id, attempt_id), attempt_id, request,
                   principal)
        res = graded(request, principal, attempt_id, out)
        if claimed:
            clear_placement_guest_cookie(res if isinstance(res, Response) else response)
        return res

    @router.get("/attempts/{attempt_id}/result")
    def result(attempt_id: str, request: Request, response: Response,
               learner_id: str = LEARNER, principal: Principal = Depends(learner_principal)):
        claimed = claim_guest_attempt(request, principal, attempt_id)
        out = call(lambda svc: svc.result(learner_id, attempt_id), attempt_id, request,
                   principal)
        res = graded(request, principal, attempt_id, out)
        if claimed:
            clear_placement_guest_cookie(res if isinstance(res, Response) else response)
        return res

    @router.post("/attempts/{attempt_id}/cancel")
    def cancel(attempt_id: str, body: CancelBody, request: Request,
               learner_id: str | None = Query(None, pattern=LEARNER_PATTERN)):
        principal, actor_id, _ = placement_actor(request, learner_id)
        data = body.model_dump(exclude_none=True)
        return call(lambda svc: respond(svc.cancel(actor_id, attempt_id, data)), attempt_id,
                    request, principal)

    @router.get("/attempts/{attempt_id}/trace")
    def trace(attempt_id: str, request: Request, learner_id: str = LEARNER,
              principal: Principal = Depends(learner_principal)):
        def rows(svc):
            run_id = svc.trace_run_id(learner_id, attempt_id)
            return read_trace(SimpleNamespace(run_ids=[run_id]), svc.trace_dir)
        return call(rows, attempt_id, request, principal)

    @router.delete("/attempts/{attempt_id}", status_code=204)
    def delete(attempt_id: str, request: Request, learner_id: str = LEARNER,
               principal: Principal = Depends(learner_principal)):
        def remove(svc):
            svc.delete(learner_id, attempt_id)
            return Response(status_code=204)
        return call(remove, attempt_id, request, principal)

    return router
