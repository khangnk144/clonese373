"""UC-07 Pydantic models: examiner result, disagreement, moderator output, panel result and run."""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from agent.config import DISCLAIMER
from agent.models import StrictModel
from agent.writing.models import CRITERION, MAX_ESSAY_CHARS

PanelStatus = Literal["consensus", "moderated", "escalated_to_teacher", "failed"]
RunStatus = Literal["pending", "consensus", "moderated", "escalated_to_teacher", "failed"]
EscalationCode = Literal["moderator_requested", "off_topic_disagreement", "moderator_invalid",
                         "possible_manipulation"]
PROVISIONAL_LABEL = ("Điểm tạm thời của từng giám khảo, chưa phải điểm cuối: "
                     "bài đang chờ giáo viên duyệt.")


class Usage(StrictModel):
    calls: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: float | None = None
    latency_ms: int = 0


class ExaminerResult(StrictModel):
    examiner_id: Literal["A", "B"]
    role: str
    model: str
    prompt_version: str
    input_sha256: str
    user_input_sha256: str  # identical for A and B: the shared, code-built input
    run_id: str  # the examiner's own (sub) trace run
    overall_band: float = Field(ge=1, le=9, multiple_of=0.5)
    criteria_bands: dict[str, int]
    off_topic_signal: bool  # the model's own task_relevance == "off_topic"
    usage: Usage
    assessment: dict  # WritingAssessment dump without `essay` (offsets refer to PanelRun.essay)


class Disagreement(StrictModel):
    overall_diff: float
    max_criterion_diff: float
    criterion_diffs: dict[str, float]
    off_topic_disagreement: bool
    triggered: bool  # score disagreement only: decides whether the moderator is called
    reasons: list[str]


class ModeratorCriterion(StrictModel):
    criterion: CRITERION
    band: float = Field(ge=1, le=9, multiple_of=0.5)
    out_of_range_justification: str | None = Field(default=None, max_length=800)


class CitedEvidence(StrictModel):
    examiner: Literal["A", "B"]
    criterion: CRITERION
    evidence_index: StrictInt = Field(ge=0, le=2)


class ModeratorDraft(StrictModel):
    """What the moderator model must return (the value of the whole JSON reply)."""

    criteria: list[ModeratorCriterion] = Field(default_factory=list, max_length=4)
    cited_evidence: list[CitedEvidence] = Field(default_factory=list, max_length=12)
    rationale: str = Field(min_length=20, max_length=2500)
    decision: Literal["resolved", "escalate_to_teacher"]
    escalate_reason: str | None = Field(default=None, max_length=800)

    @model_validator(mode="after")
    def decision_shape(self):
        if self.decision == "escalate_to_teacher" and not (self.escalate_reason or "").strip():
            raise ValueError("escalate_to_teacher cần escalate_reason.")
        return self


class ResolvedCitation(StrictModel):
    examiner: Literal["A", "B"]
    criterion: CRITERION
    evidence_index: int
    quote: str
    start_char: int
    end_char: int


class ModeratorOutput(StrictModel):
    decision: Literal["resolved", "escalate_to_teacher"]
    valid: bool
    rationale: str | None = None
    escalate_reason: str | None = None
    criteria: list[ModeratorCriterion] = Field(default_factory=list)
    citations: list[ResolvedCitation] = Field(default_factory=list)
    out_of_range: list[str] = Field(default_factory=list)  # criteria outside [min, max] (justified)
    final_bands: dict[str, float] | None = None
    final_overall: float | None = None
    repairs: int = 0
    model: str = "unknown"
    prompt_version: str
    run_id: str
    usage: Usage
    validation_error: str | None = None  # rule text only, never essay content


class Escalation(StrictModel):
    code: EscalationCode
    detail: str


class Provisional(StrictModel):
    label: str = PROVISIONAL_LABEL
    examiner_a: dict
    examiner_b: dict
    moderator: dict | None = None


class CostSummary(StrictModel):
    calls: int
    prompt_tokens: int | None
    completion_tokens: int | None
    estimated_usd: float | None
    wall_ms: int
    per_call: dict[str, Usage]  # examiner_a / examiner_b / moderator (moderator only if called)


class PanelResult(StrictModel):
    run_id: str
    item_id: str
    task_type: Literal["task1", "task2"]
    status: PanelStatus
    examiners: list[ExaminerResult] = Field(default_factory=list)
    disagreement: Disagreement | None = None
    moderator_called: bool = False
    moderator: ModeratorOutput | None = None
    final_bands: dict[str, float] | None = None
    final_overall: float | None = Field(default=None, ge=1, le=9, multiple_of=0.5)
    final_source: Literal["consensus_mean", "moderator"] | None = None
    escalation: Escalation | None = None
    provisional: Provisional | None = None
    needs_teacher_review: bool = False
    flags: list[str] = Field(default_factory=list)
    cost: CostSummary | None = None
    disclaimer: Literal[DISCLAIMER] = DISCLAIMER
    error: str | None = None

    @model_validator(mode="after")
    def final_shape(self):
        has_final = self.final_overall is not None
        if has_final != (self.final_bands is not None):
            raise ValueError("final_bands và final_overall phải cùng có hoặc cùng không.")
        if self.status in ("consensus", "moderated") and not has_final:
            raise ValueError("Trạng thái có điểm cuối thì phải có điểm cuối.")
        if self.status in ("escalated_to_teacher", "failed") and has_final:
            raise ValueError("Bài chuyển giáo viên hoặc lỗi không có điểm cuối.")
        return self


class PanelRun(StrictModel):
    run_id: str
    item_id: str
    bank_item: dict
    bank_version: str
    essay: str = Field(min_length=1, max_length=MAX_ESSAY_CHARS)
    from_attempt_id: str | None = None
    status: RunStatus = "pending"
    created_at: float
    checks: dict | None = None
    result: PanelResult | None = None
    error: str | None = None
