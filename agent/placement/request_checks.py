"""Typed placement errors and the learner-input checks run BEFORE any graph resume.

A rejected request never touches the checkpointed state."""

import hashlib
import json
import re

from agent.placement.bank import CHOICE_TYPES
from agent.writing.injection import normalise

MAX_SHORT_ANSWER, MAX_SPEAKING_ANSWER, MAX_WRITING = 100, 1000, 3000
# The estimator's reserved delimiters, in any case, spacing, width or zero-width variant
# (normalise applies NFKC and strips Cf chars). Learner text holding one could close the DATA block.
_MARKER = re.compile(r"<<<\s*learner_response_(?:start|end)\s*>>>", re.IGNORECASE)
MESSAGES = {
    "attempt_not_found": "Không tìm thấy bài kiểm tra đầu vào này.",
    "attempt_busy": "Bài kiểm tra đang xử lý một thao tác khác; hãy thử lại sau giây lát.",
    "active_attempt_exists": "Bạn đang có một bài kiểm tra đầu vào chưa hoàn thành.",
    "item_not_current": "Câu hỏi này không còn là câu hiện tại.",
    "wrong_phase": "Thao tác không phù hợp với phần đang làm.",
    "attempt_closed": "Bài kiểm tra đã kết thúc.",
    "request_id_reused": "request_id này đã được dùng cho một thao tác khác.",
    "invalid_answer": "Câu trả lời không hợp lệ cho loại câu hỏi này.",
    "confirmation_required": "Cần xác nhận trước khi thực hiện thao tác không thể hoàn tác.",
    "invalid_request": "Dữ liệu gửi lên không hợp lệ.",
    "section_locked": "Phần này đã nộp hoặc đã bỏ qua; không thể làm lại.",
    "model_not_configured": "Chưa cấu hình model để ước lượng Writing/Speaking (thiếu "
                            "OPENAI_API_KEY trong .env). Bài làm đã lưu.",
    "attempt_in_progress": "Chỉ xem được trace sau khi bài kiểm tra kết thúc.",
}


class PlacementError(Exception):
    def __init__(self, status: int, code: str, detail: str | None = None, **extra):
        super().__init__(code)
        self.status, self.code, self.extra = status, code, extra
        self.detail = detail or MESSAGES[code]

    def body(self) -> dict:
        return {"detail": self.detail, "code": self.code, **self.extra}


def has_reserved_marker(text: str) -> bool:
    return bool(_MARKER.search(normalise(text)))


def fingerprint(route: str, body: dict) -> str:
    text = json.dumps({"route": route, "body": body}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def answer_action(question_type: str, options: list | None, body: dict) -> dict:
    """Exactly one of `choice` / `text` / `skipped: true`, matching the question type."""
    given = [k for k in ("choice", "text") if body.get(k) is not None]
    if body.get("skipped") is True:
        given.append("skipped")
    if len(given) != 1:
        raise PlacementError(400, "invalid_answer")
    if given == ["skipped"]:
        return {"type": "answer", "skipped": True}
    if question_type in CHOICE_TYPES:
        choice = body.get("choice")
        if not isinstance(choice, int) or isinstance(choice, bool) \
                or not 0 <= choice < len(options or []):
            raise PlacementError(400, "invalid_answer")
        return {"type": "answer", "choice": choice}
    limit = MAX_SHORT_ANSWER if question_type == "short_answer" else MAX_SPEAKING_ANSWER
    text = body.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > limit \
            or has_reserved_marker(text):
        raise PlacementError(400, "invalid_answer")
    return {"type": "answer", "text": text}


def submit_action(skill: str, state: dict, body: dict) -> dict:
    status = state["sections"].get(skill)
    if status in ("completed", "skipped"):
        raise PlacementError(409, "section_locked")
    if skill != state["phase"]:
        raise PlacementError(409, "wrong_phase", phase=state["phase"])
    if body.get("confirmed") is not True:
        raise PlacementError(400, "confirmation_required")
    text = body.get("text")
    if skill == "writing":
        if not isinstance(text, str) or len(text) > MAX_WRITING or has_reserved_marker(text):
            raise PlacementError(400, "invalid_request")
    elif text is not None:
        raise PlacementError(400, "invalid_request")
    action = {"type": "submit", "skill": skill, "confirmed": True}
    return {**action, "text": text} if skill == "writing" else action
