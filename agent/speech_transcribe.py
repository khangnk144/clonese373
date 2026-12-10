"""Speech-to-text for optional voice answers: audio bytes in, transcript text out.

Privacy: the audio lives only in memory for the duration of one call. It is never written to
disk, logged or traced, and neither is the transcript. The transcript is untrusted text exactly
like a typed answer; this module neither scores nor interprets it (Pronunciation stays
not_assessed)."""

import logging

import httpx

from agent.config import AsrSettings

log = logging.getLogger("uvicorn.error")

# MediaRecorder gives webm/opus (Chrome, Firefox, Edge), ogg (Firefox) or mp4 (Safari).
EXTENSIONS = {
    "audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav", "audio/x-wav": "wav",
    "audio/wave": "wav", "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/x-m4a": "m4a",
}
FAILED = "Không chuyển được giọng nói thành văn bản. Hãy thử lại hoặc gõ câu trả lời."


class SpeechError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def base_content_type(header: str | None) -> str:
    """`audio/webm;codecs=opus` -> `audio/webm`."""
    return (header or "").split(";", 1)[0].strip().lower()


def check_content_type(header: str | None) -> str:
    content_type = base_content_type(header)
    if content_type not in EXTENSIONS:
        raise SpeechError(415, "Định dạng ghi âm không được hỗ trợ.")
    return content_type


class Transcriber:
    """`transport` lets tests replace only the outbound HTTP call."""

    def __init__(self, settings: AsrSettings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def transcribe(self, audio: bytes, content_type: str) -> str:
        s = self.settings
        form = {"model": s.model, **({"language": s.language} if s.language else {})}
        files = {"file": (f"answer.{EXTENSIONS[content_type]}", audio, content_type)}
        try:
            async with httpx.AsyncClient(
                proxy=s.proxy, timeout=s.timeout, follow_redirects=False, trust_env=False,
                transport=self.transport,
            ) as client:
                response = await client.post(
                    f"{s.base_url}/asr/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {s.api_key}"}, data=form, files=files)
        except httpx.HTTPError as exc:
            log.warning("asr request failed: %s", type(exc).__name__)
            raise SpeechError(502, FAILED) from None
        if response.status_code in (400, 415, 422):
            raise SpeechError(422, "Không đọc được đoạn ghi âm. Hãy ghi lại hoặc gõ câu trả lời.")
        if response.status_code != 200:
            log.warning("asr gateway answered HTTP %s", response.status_code)
            raise SpeechError(502, FAILED)
        try:
            text = response.json()["text"]
        except (ValueError, KeyError, TypeError):
            raise SpeechError(502, FAILED) from None
        if not isinstance(text, str):
            raise SpeechError(502, FAILED)
        text = text.strip()
        if not text:
            raise SpeechError(422, "Không nghe thấy giọng nói trong đoạn ghi âm. Hãy thử lại.")
        return text
