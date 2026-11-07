"""Validation of uploaded session files: they re-enter the store, so they are untrusted."""

import re

import anyio.from_thread

from agent.bank import bank_version, validate_bank
from agent.models import Session, SpeakingAssessment
from agent.tools import compute_band
from api.views import session_view

SESSION_ID = re.compile(r"[0-9a-f]{32}")
MAX_IMPORT_BYTES = 5_000_000


def _check_assessment(session):
    result = session.assessment
    if session.part != "completed":
        raise ValueError("Kết quả chấm chỉ hợp lệ khi phiên đã hoàn thành.")
    assessment = SpeakingAssessment.model_validate(result)
    if assessment.transcript != "\n".join(a.text for a in session.answers):
        raise ValueError("Transcript của kết quả không khớp các câu trả lời.")
    bands = [c.band for c in assessment.criteria if c.band is not None]
    if assessment.overall_band != compute_band(bands):
        raise ValueError("Band tổng không khớp ba tiêu chí.")


def parse_session_file(raw):
    """Return a consistent Session or raise ValueError."""
    session = Session.model_validate_json(raw)
    if not SESSION_ID.fullmatch(session.session_id):
        raise ValueError("session_id phải gồm 32 ký tự hex.")
    item = session.bank_item
    validate_bank([item], allow_drafts=True)
    if session.item_id != item["item_id"] or session.bank_version != bank_version(item):
        raise ValueError("Bộ đề nhúng trong phiên không khớp phiên bản đã ghi.")
    if session.assessment is not None:
        _check_assessment(session)
    elif session.part == "completed":
        raise ValueError("Phiên hoàn thành phải có kết quả chấm.")
    if session.part == "assessment" and session.pending_action != "assess":
        raise ValueError("Trạng thái phiên không nhất quán (assessment).")
    if session.part == "part2_prepare" and session.preparation_started_at is None:
        raise ValueError("Thiếu thời điểm bắt đầu chuẩn bị Part 2.")
    if session.part == "completed" and session.pending_action:
        raise ValueError("Phiên hoàn thành không thể còn bước chờ.")
    session_view(session, 0, 0)  # proves the embedded bank item renders
    return session


async def _read_capped(request, limit):
    """Body bytes, or None as soon as the stream exceeds `limit`."""
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def load_upload(request):
    """Called from a sync endpoint (worker thread): check headers and size, then parse."""
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind != "application/json":
        raise ValueError("Tệp phiên phải gửi dạng application/json.")
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_IMPORT_BYTES:
        raise ValueError("Tệp phiên quá lớn.")
    raw = anyio.from_thread.run(_read_capped, request, MAX_IMPORT_BYTES)
    if raw is None:
        raise ValueError("Tệp phiên quá lớn.")
    return parse_session_file(raw)
