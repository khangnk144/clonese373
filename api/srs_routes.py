"""Endpoint UC-06 (ôn từ vựng SRS). Không có logic lịch ôn ở đây: chỉ gọi VocabCoach/SrsTools."""

import json
import logging
import string
import time
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from agent.config import ROOT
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
from api.auth import learner_principal, scoped_learner
from api.lookup import HEX32
from api.progress_hooks import progress_of

log = logging.getLogger("uvicorn.error")

# Ký tự rộng bằng 0 qua được str.strip() nhưng không phải chủ đề thật.
INVISIBLE = "\u200b\u200c\u200d\u2060\ufeff"

LEARNER = Depends(scoped_learner)  # no-auth: ?learner_id= (default "local"); auth: the caller


class AddCardBody(BaseModel):
    word: str = Field(min_length=1, max_length=60)
    context: str | None = Field(default=None, max_length=600)  # câu người học đã viết
    source: Literal["manual", "topic", "writing_lexis", "speaking_lexis"] = "manual"
    meaning: str | None = Field(default=None, max_length=300)
    example: str | None = Field(default=None, max_length=300)
    collocations: list[str] = Field(default_factory=list, max_length=6)
    forms: list[str] = Field(default_factory=list, max_length=8)


class TopicBody(BaseModel):
    topic: str = Field(min_length=1, max_length=60)

    @field_validator("topic")
    @classmethod
    def strip_topic(cls, value: str) -> str:
        value = value.strip(INVISIBLE + string.whitespace)
        if not any(ch.isalpha() for ch in value):
            raise ValueError("Hãy nhập chủ đề.")
        return value


class ReviewBody(BaseModel):
    card_id: str = Field(min_length=1, max_length=40)
    kind: Literal["fill", "use"]
    answer: str = Field(max_length=500)


class FlashcardReviewBody(BaseModel):
    card_id: str = Field(min_length=1, max_length=40)
    rating: Literal["easy", "medium", "hard", "known"]


def build_router(store: SrsStore, model_factory, clock=None, trace_dir: Path | None = None):
    router = APIRouter(prefix="/api/srs", dependencies=[Depends(learner_principal)])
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

    def coach(learner_id: str, model=None, trace: Trace | None = None) -> VocabCoach:
        trace = trace or Trace(trace_dir)
        return VocabCoach(model, SrsTools(store, learner_id, trace, today), trace)

    def run_ref(trace: Trace | None) -> dict:
        # Trace chỉ có tệp khi đã phát sự kiện; lỗi xảy ra trước đó thì không có gì để xem.
        return {"run_id": trace.run_id} if trace and trace.path.exists() else {}

    def guarded(run, trace: Trace | None = None):
        """`trace` của request được gắn vào cả lỗi để UI vẫn xem được tiến trình agent."""
        def fail(status, detail, **extra):
            return err(status, detail, **run_ref(trace), **extra)

        try:
            return run()
        except DuplicateCardError as exc:
            return fail(409, str(exc), card=exc.card)
        except CardNotFound as exc:
            return fail(404, str(exc))
        except (InvalidCard, SrsError, ValueError) as exc:
            return fail(400, str(exc))
        except ScopeError as exc:
            return fail(403, str(exc))
        except StorageUnavailable as exc:
            return fail(503, str(exc))
        except (ModelError, CardGenerationError) as exc:
            return fail(502, str(exc))

    def note_review(request: Request, learner_id: str) -> None:
        """Count the review in the gradebook (weekly vocab target); never fails the review."""
        progress = progress_of(request)
        if progress is None:
            return
        try:
            progress.record_activity(learner_id, "vocab_review")
        except Exception:  # noqa: BLE001
            log.exception("recording the vocab review activity failed")

    @router.get("/trace/{run_id}")
    def run_trace(run_id: str):
        # run_id đi thẳng vào tên tệp: chỉ nhận đúng 32 ký tự hex để chặn path traversal.
        if not HEX32.fullmatch(run_id):
            return err(400, "run_id không hợp lệ.")
        path = (trace_dir or ROOT / "runtime" / "traces") / f"{run_id}.jsonl"
        if not path.exists():
            return err(404, "Không tìm thấy tiến trình này.")
        rows = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:  # dòng cuối bị cắt dở khi ghi: bỏ qua, giữ phần còn lại
                continue
            if isinstance(row, dict):
                rows.append(row)
        return sorted(rows, key=lambda row: row.get("timestamp", 0))

    @router.get("/stats")
    def stats(learner_id: str = LEARNER, on: str | None = None):
        return guarded(lambda: coach(learner_id).tools.srs_stats(on=parse_day(on)))

    @router.get("/cards")
    def cards(learner_id: str = LEARNER):
        return guarded(lambda: store.list_cards(learner_id))

    @router.post("/cards", status_code=201)
    def add_card(body: AddCardBody, learner_id: str = LEARNER):
        trace = Trace(trace_dir)  # một trace cho cả request: kiểm tra trùng, model và lưu thẻ

        def run():
            if body.meaning and body.example:  # người học tự nhập: không cần gọi model
                outcome = coach(learner_id, trace=trace).add_manual(
                    body.word, body.meaning, body.example, body.collocations, body.forms,
                    body.source)
            else:
                # Kiểm tra trùng trước khi dựng model: từ đã có thì báo 409 dù chưa cấu hình model.
                duplicate = coach(learner_id, trace=trace).find_duplicate(body.word)
                if duplicate:
                    return err(409, duplicate["message"], card=duplicate["card"],
                               **run_ref(trace))
                try:
                    model = model_factory()
                except ValueError as exc:
                    return err(503, str(exc), **run_ref(trace))
                outcome = coach(learner_id, model, trace).add_word(
                    body.word, body.context, body.source)
            if outcome["status"] == "duplicate":
                return err(409, outcome["message"], card=outcome["card"], **run_ref(trace))
            return {**outcome["card"], "run_id": trace.run_id}

        return guarded(run, trace)

    @router.post("/topic/suggest")
    def suggest_topic(body: TopicBody, learner_id: str = LEARNER):
        trace = Trace(trace_dir)

        def run():
            try:
                model = model_factory()
            except ValueError as exc:
                return err(503, str(exc), **run_ref(trace))
            result = coach(learner_id, model, trace).suggest_words(body.topic)
            return {**result, "run_id": trace.run_id}

        return guarded(run, trace)

    @router.delete("/cards/{card_id}", status_code=204)
    def delete_card(card_id: str, learner_id: str = LEARNER):
        return guarded(lambda: store.delete_card(learner_id, card_id))

    @router.get("/review/next")
    def next_question(learner_id: str = LEARNER, on: str | None = None):
        return guarded(lambda: coach(learner_id).next_question(parse_day(on)))

    @router.post("/review")
    def review(body: ReviewBody, request: Request, learner_id: str = LEARNER,
               on: str | None = None):
        trace = Trace(trace_dir)

        def run():
            model = None
            if body.kind == "use":  # chỉ câu tự đặt cần model chấm nghĩa; điền từ chấm bằng code
                try:
                    model = model_factory()
                except ValueError:  # chưa cấu hình model: chấm bằng quy tắc, không chặn buổi ôn
                    model = None
            result = coach(learner_id, model, trace).submit_answer(
                body.card_id, body.kind, body.answer, parse_day(on))
            note_review(request, learner_id)
            return {**result, "run_id": trace.run_id}

        return guarded(run, trace)

    @router.post("/flashcards/review")
    def flashcard_review(body: FlashcardReviewBody, request: Request, learner_id: str = LEARNER,
                         on: str | None = None):
        def run():
            card = store.record_flashcard_review(
                learner_id, body.card_id, body.rating, parse_day(on) or today())
            note_review(request, learner_id)
            return {"card": card}

        return guarded(run)

    return router
