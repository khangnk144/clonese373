"""Bốn tool SRS theo đặc tả: srs_add_card, srs_get_due, srs_review, srs_stats.
Chỉ hoạt động trên thẻ của người học hiện tại. Trace chỉ ghi metadata, không ghi câu trả lời."""

import time
from datetime import date

from agent.srs.store import SrsStore


class ScopeError(PermissionError):
    pass


class SrsTools:
    names = ("srs_add_card", "srs_get_due", "srs_review", "srs_stats")

    def __init__(self, store: SrsStore, learner_id: str, trace, today):
        self.store, self.learner_id, self.trace, self.today = store, learner_id, trace, today

    def _scope(self, learner_id: str | None):
        if learner_id is not None and learner_id != self.learner_id:
            self.trace.emit("tool_failed", tool="scope_check", error_type="ScopeError")
            raise ScopeError("Chỉ được thao tác trên thẻ của người học hiện tại.")

    def _call(self, name: str, arguments: dict, work, summarize):
        started = time.perf_counter()
        self.trace.emit("tool_started", tool=name, scope="current_learner", arguments=arguments)
        try:
            result = work()
        except Exception as exc:
            self.trace.emit("tool_failed", tool=name, error_type=type(exc).__name__,
                            duration_ms=round((time.perf_counter() - started) * 1000))
            raise
        self.trace.emit("tool_completed", tool=name, scope="current_learner",
                        result=summarize(result),
                        duration_ms=round((time.perf_counter() - started) * 1000))
        return result

    def srs_add_card(self, word, meaning, example, collocations=None, forms=None,
                     source="manual", unique_word=False) -> dict:
        return self._call(
            "srs_add_card", {"word": word, "source": source},
            lambda: self.store.add_card(self.learner_id, word, meaning, example, collocations,
                                        forms, source, self.today(), unique_word),
            lambda card: {"card_id": card["card_id"], "due_date": card["due_date"]},
        )

    def srs_get_due(self, learner_id: str | None = None, on: date | None = None,
                    limit: int | None = None) -> list[dict]:
        self._scope(learner_id)
        on = on or self.today()
        return self._call(
            "srs_get_due", {"date": on.isoformat(), "limit": limit},
            lambda: self.store.get_due(self.learner_id, on, limit),
            lambda cards: {"count": len(cards)},
        )

    def srs_review(self, card_id: str, grade: int, on: date | None = None) -> dict:
        on = on or self.today()
        return self._call(
            "srs_review", {"card_id": card_id, "grade": grade},
            lambda: self.store.review(self.learner_id, card_id, grade, on),
            lambda card: {"card_id": card["card_id"], "interval": card["interval"],
                          "ease": card["ease"], "due_date": card["due_date"]},
        )

    def srs_stats(self, learner_id: str | None = None, on: date | None = None) -> dict:
        self._scope(learner_id)
        on = on or self.today()
        return self._call("srs_stats", {}, lambda: self.store.stats(self.learner_id, on),
                          lambda stats: stats)
