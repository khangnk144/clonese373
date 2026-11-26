"""Endpoint UC-01 (kiểm tra đầu vào). Không có logic bài kiểm tra ở đây: chỉ gọi PlacementService.

Hợp đồng HTTP: docs/uc01-placement.md."""

import logging
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, StrictBool, StrictInt

from agent.placement.bank import AUDIO_ROUTE, BankUnavailable, audio_file
from agent.placement.request_checks import MESSAGES, PlacementError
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
    Placement traces are read only from the service's own trace folder."""
    router = APIRouter(prefix="/api/placement")

    def call(run, attempt_id: str | None = None):
        if attempt_id is not None and not HEX32.fullmatch(attempt_id):
            return JSONResponse({"detail": MESSAGES["attempt_not_found"],
                                 "code": "attempt_not_found"}, status_code=404)
        try:
            return run(service_factory())
        except PlacementError as exc:
            return JSONResponse(exc.body(), status_code=exc.status)
        except BankUnavailable as exc:
            payload = dict(exc.payload)
            return JSONResponse({"detail": payload.pop("detail"), "code": exc.code, **payload},
                                status_code=503)
        except Exception:  # noqa: BLE001 - HTTP boundary: never leak internals
            log.exception("placement request failed")
            return JSONResponse({"detail": "Lỗi nội bộ của máy chủ."}, status_code=500)

    def respond(result):
        status, body = result
        return JSONResponse(body, status_code=status)

    @router.get(AUDIO_ROUTE.removeprefix("/api/placement") + "{name}")
    def audio(name: str):
        """Read-only Listening audio from data/bank/audio: mp3 only, no other folder."""
        path = audio_file(name)
        if path is None:
            return JSONResponse({"detail": "Không tìm thấy tệp audio."}, status_code=404)
        return FileResponse(path, media_type="audio/mpeg")

    @router.post("/attempts")
    def start(body: StartBody, learner_id: str = LEARNER):
        return call(lambda svc: respond(svc.start(learner_id, body.request_id)))

    @router.get("/attempts/{attempt_id}")
    def get_state(attempt_id: str, learner_id: str = LEARNER):
        return call(lambda svc: svc.get(learner_id, attempt_id), attempt_id)

    @router.post("/attempts/{attempt_id}/answer")
    def answer(attempt_id: str, body: AnswerBody, learner_id: str = LEARNER):
        data = body.model_dump(exclude_none=True)
        return call(lambda svc: respond(svc.answer(learner_id, attempt_id, data)), attempt_id)

    @router.post("/attempts/{attempt_id}/sections/{skill}/submit")
    def submit(attempt_id: str, skill: Literal["reading", "listening", "writing", "speaking"],
               body: SubmitBody, learner_id: str = LEARNER):
        data = body.model_dump(exclude_none=True)
        return call(lambda svc: respond(svc.submit(learner_id, attempt_id, skill, data)),
                    attempt_id)

    @router.post("/attempts/{attempt_id}/finalize")
    def finalize(attempt_id: str, learner_id: str = LEARNER):
        return call(lambda svc: svc.finalize(learner_id, attempt_id), attempt_id)

    @router.get("/attempts/{attempt_id}/result")
    def result(attempt_id: str, learner_id: str = LEARNER):
        return call(lambda svc: svc.result(learner_id, attempt_id), attempt_id)

    @router.post("/attempts/{attempt_id}/cancel")
    def cancel(attempt_id: str, body: CancelBody, learner_id: str = LEARNER):
        data = body.model_dump(exclude_none=True)
        return call(lambda svc: respond(svc.cancel(learner_id, attempt_id, data)), attempt_id)

    @router.get("/attempts/{attempt_id}/trace")
    def trace(attempt_id: str, learner_id: str = LEARNER):
        def rows(svc):
            run_id = svc.trace_run_id(learner_id, attempt_id)
            return read_trace(SimpleNamespace(run_ids=[run_id]), svc.trace_dir)
        return call(rows, attempt_id)

    @router.delete("/attempts/{attempt_id}", status_code=204)
    def delete(attempt_id: str, learner_id: str = LEARNER):
        def remove(svc):
            svc.delete(learner_id, attempt_id)
            return Response(status_code=204)
        return call(remove, attempt_id)

    return router
