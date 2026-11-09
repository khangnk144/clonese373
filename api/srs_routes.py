"""Endpoint UC-06 (ôn từ vựng SRS). Không có logic lịch ôn ở đây: chỉ gọi VocabCoach/SrsTools."""

import time
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.provider import ModelError
from agent.srs.coach import CardGenerationError, VocabCoach
from agent.srs.store import (
    CardNotFound,
    DuplicateCardError,
    InvalidCard,
    SrsError,
    SrsStore,
    StorageUnavailable,
)
from agent.srs.tools import ScopeError, SrsTools
from agent.trace import Trace

LEARNER = Query("local", pattern=r"^[A-Za-z0-9_-]{1,40}$")


class AddCardBody(BaseModel):
    word: str = Field(min_length=1, max_length=60)
    context: str | None = Field(default=None, max_length=600)  # câu người học đã viết
    source: Literal["manual", "topic", "writing_lexis", "speaking_lexis"] = "manual"
    meaning: str | None = Field(default=None, max_length=300)
    example: str | None = Field(default=None, max_length=300)
    collocations: list[str] = Field(default_factory=list, max_length=6)
    forms: list[str] = Field(default_factory=list, max_length=8)


class ReviewBody(BaseModel):
    card_id: str = Field(min_length=1, max_length=40)
    kind: Literal["fill", "use"]
    answer: str = Field(max_length=500)


def build_router(store: SrsStore, model_factory, clock=None, trace_dir: Path | None = None):
    router = APIRouter(prefix="/api/srs")
    clock = clock or time.time

    def err(status, detail, **extra):
        return JSONResponse({"detail": detail, **extra}, status_code=status)

    def today() -> date:
        return date.fromtimestamp(clock())

    def parse_day(on: str | None) -> date | None:
        if on is None:
            return None
        try:
            return date.fromisoformat(on)
        except ValueError:
            raise SrsError("Ngày phải có dạng YYYY-MM-DD.") from None

    def coach(learner_id: str, model=None) -> VocabCoach:
        trace = Trace(trace_dir)
        return VocabCoach(model, SrsTools(store, learner_id, trace, today), trace)

    def guarded(run):
        try:
            return run()
        except DuplicateCardError as exc:
            return err(409, str(exc), card=exc.card)
        except CardNotFound as exc:
            return err(404, str(exc))
        except (InvalidCard, SrsError, ValueError) as exc:
            return err(400, str(exc))
        except ScopeError as exc:
            return err(403, str(exc))
        except StorageUnavailable as exc:
            return err(503, str(exc))
        except (ModelError, CardGenerationError) as exc:
            return err(502, str(exc))

    @router.get("/stats")
    def stats(learner_id: str = LEARNER, on: str | None = None):
        return guarded(lambda: coach(learner_id).tools.srs_stats(on=parse_day(on)))

    @router.get("/cards")
    def cards(learner_id: str = LEARNER):
        return guarded(lambda: store.list_cards(learner_id))

    @router.post("/cards", status_code=201)
    def add_card(body: AddCardBody, learner_id: str = LEARNER):
        def run():
            if body.meaning and body.example:  # người học tự nhập: không cần gọi model
                outcome = coach(learner_id).add_manual(
                    body.word, body.meaning, body.example, body.collocations, body.forms,
                    body.source)
            else:
                try:
                    model = model_factory()
                except ValueError as exc:
                    return err(503, str(exc))
                outcome = coach(learner_id, model).add_word(body.word, body.context, body.source)
            if outcome["status"] == "duplicate":
                return err(409, outcome["message"], card=outcome["card"])
            return outcome["card"]

        return guarded(run)

    @router.delete("/cards/{card_id}", status_code=204)
    def delete_card(card_id: str, learner_id: str = LEARNER):
        return guarded(lambda: store.delete_card(learner_id, card_id))

    @router.get("/review/next")
    def next_question(learner_id: str = LEARNER, on: str | None = None):
        return guarded(lambda: coach(learner_id).next_question(parse_day(on)))

    @router.post("/review")
    def review(body: ReviewBody, learner_id: str = LEARNER, on: str | None = None):
        return guarded(lambda: coach(learner_id).submit_answer(
            body.card_id, body.kind, body.answer, parse_day(on)))

    return router
