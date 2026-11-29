"""Pydantic models and constants of the gradebook."""

from typing import Literal

from pydantic import BaseModel, Field

SKILLS = ("listening", "reading", "writing", "speaking")
UCS = ("uc01", "uc02", "uc03", "uc07", "uc09")
TASKS = ("task1", "task2", "full", "part1", "part2", "part3", "section")
CONFIDENCES = ("low", "medium", "high")
REVIEW_STATUSES = ("not_required", "pending", "approved", "adjusted", "rejected")
REVIEW_REASONS = ("moderator_escalated", "jump_vs_previous", "integrity_flag", "low_confidence")
ACTIVITY_KINDS = ("vocab_review", "writing_practice", "speaking_practice", "reading_practice",
                  "listening_practice")
REVIEWED_SKILLS = ("writing", "speaking")
INTEGRITY_FLAGS = frozenset({"off_topic", "possible_plagiarism", "injection_detected"})
JUMP_THRESHOLD = 1.0

ESTIMATE_DISCLAIMER = ("Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, "
                       "không thay thế điểm thi chính thức")
BAND_SOURCE_LABELS = {
    "ai_estimate": "Điểm ước lượng do AI chấm",
    "teacher_approved": "Giáo viên đã duyệt điểm AI",
    "teacher_adjusted": "Giáo viên đã điều chỉnh điểm",
    "pending_review": "Đang chờ giáo viên duyệt",
    "rejected": "Giáo viên không công nhận điểm này",
}

Skill = Literal["listening", "reading", "writing", "speaking"]


class NewScore(BaseModel):
    """What the review rules look at for a score that is about to be stored."""

    skill: str
    ai_band: float
    flags: list[str] = Field(default_factory=list)
    confidence: str | None = None
    escalated: bool = False


class ScoreRecord(BaseModel):
    record_id: str
    learner_id: str
    skill: str
    uc: str
    attempt_ref: str
    task: str | None = None
    ai_band: float
    criteria: dict | None = None
    flags: list[str] = Field(default_factory=list)
    confidence: str | None = None
    weaknesses: list[str] = Field(default_factory=list)
    review_status: str = "not_required"
    review_reason: str | None = None
    teacher_band: float | None = None
    reviewed_by: str | None = None
    reviewed_at: float | None = None
    teacher_note: str | None = None
    simulated: bool = False
    created_at: float


class Activity(BaseModel):
    learner_id: str
    kind: str
    count: int
    at: float
