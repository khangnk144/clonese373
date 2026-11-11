"""UC-02 Pydantic models: model draft, final WritingAssessment, stored attempt."""

import re
from typing import Literal

from pydantic import Field, StrictInt, model_validator

from agent.config import DISCLAIMER
from agent.models import StrictModel
from agent.writing.checks import compute_writing_band, count_words
from agent.writing.off_topic_caps import NOTE_ROOM, OffTopicLevel, caps_for, off_topic_level

TASK1_CRITERIA = ("task_achievement", "coherence_cohesion", "lexical_resource",
                  "grammatical_range_accuracy")
TASK2_CRITERIA = ("task_response", *TASK1_CRITERIA[1:])
CRITERIA_BY_TASK = {"task1": TASK1_CRITERIA, "task2": TASK2_CRITERIA}
MIN_WORDS = {"task1": 150, "task2": 250}
MAX_ESSAY_CHARS = 12000
MAX_QUOTE_CHARS = 600
MAX_ORIGINAL_CHARS = 400
CRITERION = Literal["task_achievement", "task_response", "coherence_cohesion",
                    "lexical_resource", "grammatical_range_accuracy"]
CHUNK_ID = re.compile(r"writing:(task[12]):([a-z_]+):([1-9]):[0-9a-zA-Z_]+")


class QuoteDraft(StrictModel):
    quote: str = Field(min_length=3, max_length=MAX_QUOTE_CHARS)


class CriterionDraft(StrictModel):
    criterion: CRITERION
    band: StrictInt = Field(ge=1, le=9)
    evidence: list[QuoteDraft] = Field(min_length=1, max_length=3)
    descriptor_refs: list[str] = Field(min_length=1, max_length=4)
    comment: str = Field(min_length=10, max_length=1500)


class Correction(StrictModel):
    original: str = Field(min_length=1, max_length=MAX_ORIGINAL_CHARS)
    suggestion: str = Field(min_length=1, max_length=400)
    reason: str = Field(min_length=5, max_length=600)
    category: Literal["grammar", "lexis", "cohesion", "task"]


class WritingDraft(StrictModel):
    criteria: list[CriterionDraft] = Field(min_length=4, max_length=4)
    corrections: list[Correction] = Field(min_length=1, max_length=8)
    task_relevance: Literal["on_topic", "partially_off_topic", "off_topic"]


class FinalEvidence(StrictModel):
    quote: str = Field(min_length=3, max_length=MAX_QUOTE_CHARS)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)


class AssessedCriterion(StrictModel):
    criterion: CRITERION
    band: StrictInt = Field(ge=1, le=9)
    evidence: list[FinalEvidence] = Field(min_length=1, max_length=3)
    descriptor_refs: list[str] = Field(min_length=1, max_length=5)  # up to 4 cited + 1 cap descriptor
    comment: str = Field(min_length=10, max_length=1500 + NOTE_ROOM)


class PlagiarismResult(StrictModel):
    score: float = Field(ge=0, le=1)
    threshold: float = Field(ge=0, le=1)
    flagged: bool
    corpus_available: bool


class RelevanceResult(StrictModel):
    similarity: float
    keyword_coverage: float = Field(ge=0, le=1)
    code_off_topic: bool  # the code check alone
    model_task_relevance: Literal["on_topic", "partially_off_topic", "off_topic"]
    off_topic_level: OffTopicLevel  # confirmed = both say off-topic, suspected = exactly one
    off_topic: bool  # level != none (drives the off_topic flag)

    @model_validator(mode="after")
    def validate_level(self):
        level = off_topic_level(self.code_off_topic, self.model_task_relevance)
        if self.off_topic_level != level or self.off_topic != (level != "none"):
            raise ValueError("Mức lạc đề không khớp với hai kết quả kiểm tra.")
        return self


class BankProvenance(StrictModel):
    item_id: str
    version: str
    source: str
    verification: str | None


class WritingAssessment(StrictModel):
    task_type: Literal["task1", "task2"]
    item_id: str
    word_count: int = Field(ge=0)
    criteria: list[AssessedCriterion] = Field(min_length=4, max_length=4)
    overall_band: float = Field(ge=1, le=9, multiple_of=0.5)
    corrections: list[Correction] = Field(min_length=1, max_length=8)
    flags: list[Literal["under_length", "off_topic", "possible_plagiarism", "injection_detected"]]
    plagiarism: PlagiarismResult
    relevance: RelevanceResult
    disclaimer: Literal[DISCLAIMER]
    run_id: str
    prompt_version: str
    descriptor_version: str
    bank_provenance: BankProvenance
    essay: str = Field(min_length=1, max_length=MAX_ESSAY_CHARS)

    @model_validator(mode="after")
    def validate_final(self):
        expected = CRITERIA_BY_TASK[self.task_type]
        names = [c.criterion for c in self.criteria]
        if sorted(names) != sorted(expected):
            raise ValueError("Bộ tiêu chí không khớp với loại bài viết.")
        if len(set(self.flags)) != len(self.flags):
            raise ValueError("Flags không được trùng lặp.")
        if self.word_count != count_words(self.essay):
            raise ValueError("word_count không khớp với bài viết.")
        flag_rules = {
            "under_length": self.word_count < MIN_WORDS[self.task_type],
            "off_topic": self.relevance.off_topic,
            "possible_plagiarism": self.plagiarism.flagged,
        }
        for flag, expected_value in flag_rules.items():
            if (flag in self.flags) != expected_value:
                raise ValueError(f"Flag {flag} không khớp với kết quả kiểm tra.")
        caps = caps_for(self.relevance.off_topic_level)
        for criterion in self.criteria:
            if criterion.band > caps.get(criterion.criterion, 9):
                raise ValueError("Bài lạc đề vượt giới hạn band của mức lạc đề hiện tại.")
            for evidence in criterion.evidence:
                if self.essay[evidence.start_char:evidence.end_char] != evidence.quote:
                    raise ValueError("Vị trí trích dẫn không khớp với bài viết.")
            for ref in criterion.descriptor_refs:
                match = CHUNK_ID.fullmatch(ref)
                if not match or match[1] != self.task_type or match[2] != criterion.criterion:
                    raise ValueError("descriptor_ref không thuộc loại bài/tiêu chí này.")
        for correction in self.corrections:
            if correction.original not in self.essay:
                raise ValueError("Sửa lỗi phải trích đúng nguyên văn bài viết.")
        if self.overall_band != compute_writing_band([c.band for c in self.criteria]):
            raise ValueError("overall_band không khớp với phép tính từ 4 band tiêu chí.")
        return self


class WritingAttempt(StrictModel):
    attempt_id: str
    item_id: str
    bank_item: dict
    bank_version: str
    essay: str
    status: Literal["pending", "completed", "failed"] = "pending"
    created_at: float
    checks: dict | None = None
    assessment: dict | None = None
    error: str | None = None
    run_ids: list[str] = Field(default_factory=list)
