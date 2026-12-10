"""POST /api/speech/transcribe: optional voice answer -> transcript text. Contract: docs/web-api.md.

The body is the raw audio (Content-Type audio/*), so no multipart parser is needed. Audio is read
into memory under a hard size cap, forwarded once and dropped; nothing is stored or logged."""

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from agent.config import AsrSettings
from agent.speech_transcribe import SpeechError, Transcriber, check_content_type
from api.auth import learner_principal

log = logging.getLogger("uvicorn.error")
TOO_BIG = "Đoạn ghi âm quá dài. Hãy ghi ngắn hơn (tối đa khoảng 2 phút)."


def default_transcriber() -> Transcriber:
    try:
        return Transcriber(AsrSettings.load())
    except ValueError as exc:
        raise SpeechError(503, str(exc)) from None


async def read_capped(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise SpeechError(413, TOO_BIG)
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise SpeechError(413, TOO_BIG)
        chunks.append(chunk)
    return b"".join(chunks)


def build_router(transcriber_factory=None):
    """`transcriber_factory()` builds per request so a missing key only affects this route."""
    router = APIRouter(prefix="/api/speech")
    make = transcriber_factory or default_transcriber

    @router.post("/transcribe", dependencies=[Depends(learner_principal)])
    async def transcribe(request: Request):
        try:
            content_type = check_content_type(request.headers.get("content-type"))
            transcriber = make()
            audio = await read_capped(request, transcriber.settings.max_bytes)
            if not audio:
                raise SpeechError(400, "Đoạn ghi âm trống.")
            return {"text": await transcriber.transcribe(audio, content_type)}
        except SpeechError as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status)

    return router
