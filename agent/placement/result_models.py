"""PlacementResult schema (built and validated by code) and the one LLM draft it accepts."""

from typing import Literal

from pydantic import Field, StrictInt, model_validator

from agent.config import DISCLAIMER
from agent.models import StrictModel
from agent.placement.scoring import NO_ESTIMATE_RANGE
from agent.writing.checks import compute_writing_band

Skill = Literal["reading", "listening", "writing", "speaking"]
Level = Literal["low", "mid", "high"]
SKILLS = ("reading", "listening", "writing", "speaking")


def is_half_step(value: float) -> bool:
    return 0 <= value <= 9 and value * 2 == int(value * 2)


class SkillPlacement(StrictModel):
    skill: Skill
    band_estimate: float | None
    band_range: list[float] = Field(max_length=2)
    confidence: Literal["low", "medium", "high"]
    evidence: str = Field(min_length=1, max_length=900)

    @model_validator(mode="after")
    def consistent(self):
        band, span = self.band_estimate, self.band_range
        if band is None:
            if span != NO_ESTIMATE_RANGE or self.confidence != "low":
                raise ValueError("A skill without an estimate needs the wide band_range "
                                 "[0.0, 9.0], band_estimate null and low confidence.")
            return self
        if len(span) != 2 or not all(is_half_step(v) for v in (band, *span)):
            raise ValueError("band_estimate and band_range must be 0.5 steps within 0-9.")
        if not span[0] <= band <= span[1]:
            raise ValueError("band_range must contain band_estimate.")
        return self


class ClusterRecord(StrictModel):
    cluster_id: str
    skill: Literal["reading", "listening"]
    cluster_index: StrictInt = Field(ge=1, le=3)
    item_ids: list[str] = Field(min_length=1, max_length=5)
    prior_difficulty: Level
    correct: StrictInt = Field(ge=0)
    considered: StrictInt = Field(ge=0)
    skipped: StrictInt = Field(ge=0)
    accuracy: float | None
    raw_decision: Literal["up", "down", "stay"]
    decision: Literal["up", "down", "stay", "stop"]
    next_difficulty: Level | None
    stop_reason: Literal["converged", "skill_quota_reached", "total_cap_reached",
                         "level_exhausted", "insufficient_answers", "learner_submitted"] | None
    rl_presented_total: StrictInt = Field(ge=1, le=30)
    timestamp: float

    @model_validator(mode="after")
    def consistent(self):
        if self.correct > self.considered or self.considered + self.skipped != len(self.item_ids):
            raise ValueError("Cluster counts do not add up.")
        if (self.decision == "stop") != (self.next_difficulty is None) or \
                (self.decision == "stop") != (self.stop_reason is not None):
            raise ValueError("A stop needs a stop_reason and no next_difficulty.")
        return self


class PlacementResult(StrictModel):
    skills: list[SkillPlacement] = Field(min_length=4, max_length=4)
    overall_estimate: float | None
    items_answered: StrictInt = Field(ge=0)
    path: list[Level] = Field(max_length=6)
    recommended_focus: list[Skill] = Field(min_length=1, max_length=3)
    # "comparison": recommended_focus names the weakest of >= 2 measured skills;
    # "insufficient_evidence": fewer than 2 bands, recommended_focus lists the unmeasured skills
    # (the first 3 in test order) to complete, not weaknesses.
    focus_basis: Literal["comparison", "insufficient_evidence"]
    disclaimer: Literal[DISCLAIMER]

    @model_validator(mode="after")
    def consistent(self):
        if tuple(s.skill for s in self.skills) != SKILLS:
            raise ValueError("skills must be reading, listening, writing, speaking in that order.")
        if len(set(self.recommended_focus)) != len(self.recommended_focus):
            raise ValueError("recommended_focus must not repeat a skill.")
        bands = [s.band_estimate for s in self.skills]
        compared = sum(b is not None for b in bands) >= 2
        if (self.focus_basis == "comparison") != compared:
            raise ValueError("focus_basis is comparison exactly when >= 2 skills have a band.")
        measured = [s.skill for s in self.skills if s.band_estimate is not None]
        unmeasured = [s.skill for s in self.skills if s.band_estimate is None]
        if compared and not set(self.recommended_focus) <= set(measured):
            raise ValueError("recommended_focus may only name skills that have a band.")
        if not compared and self.recommended_focus != unmeasured[:3]:
            raise ValueError("Without a comparison recommended_focus must list the unmeasured "
                             "skills (first 3, in test order).")
        expected = None if None in bands else compute_writing_band(bands)
        if self.overall_estimate != expected:
            raise ValueError("overall_estimate must be the rounded mean of 4 bands, else null.")
        return self


class SkillEstimateDraft(StrictModel):
    """The ONLY thing the Writing/Speaking LLM call may return."""
    band: float = Field(ge=0, le=9, multiple_of=0.5)
    evidence: str = Field(min_length=10, max_length=300)
    quote: str = Field(min_length=3, max_length=160)
