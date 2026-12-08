"""Kho thẻ SRS bằng SQLite. Mọi truy vấn đều bị chặn theo learner_id."""

import json
import sqlite3
import time
from contextlib import closing
from datetime import date
from pathlib import Path
from uuid import uuid4

from agent.config import ROOT
from agent.srs.sm2 import CardState, due_date, next_state
from agent.srs.validators import contains_target, normalize

RETRIES = 3


class SrsError(ValueError):
    """Lỗi nghiệp vụ có thông báo tiếng Việt hiển thị được cho người học."""


class DuplicateCardError(SrsError):
    def __init__(self, card: dict):
        super().__init__(f"Thẻ cho từ «{card['word']}» với nghĩa này đã có "
                         f"(đến hạn ôn: {card['due_date']}).")
        self.card = card


class CardNotFound(SrsError):
    pass


class InvalidCard(SrsError):
    pass


class StorageUnavailable(RuntimeError):
    """Lỗi lưu trữ tạm thời vẫn còn sau khi đã thử lại."""


def validate_card_fields(word, meaning, example, forms):
    if not word or not word.strip() or len(word) > 60:
        raise InvalidCard("Từ cần có 1–60 ký tự.")
    if not meaning or not meaning.strip() or len(meaning) > 300:
        raise InvalidCard("Nghĩa cần có 1–300 ký tự.")
    if not example or len(example) > 300:
        raise InvalidCard("Cần một câu ví dụ (tối đa 300 ký tự).")
    if not contains_target(example, word, forms):
        raise InvalidCard(f"Câu ví dụ phải chứa từ «{word}» (hoặc biến thể hợp lệ).")


class SrsStore:
    def __init__(self, path: Path | None = None, sleep=time.sleep):
        self.path = path or ROOT / "runtime" / "srs.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.sleep = sleep
        self._run(self._create_schema)

    # ---- hạ tầng -------------------------------------------------------------------------
    def _connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def _run(self, work):
        """Thử lại khi SQLite báo khoá/bận tạm thời; hết lượt thì báo lỗi rõ ràng."""
        for attempt in range(1, RETRIES + 1):
            try:
                with closing(self._connect()) as db:
                    db.row_factory = sqlite3.Row
                    with db:
                        return work(db)
            except sqlite3.OperationalError as exc:
                text = str(exc).lower()
                if not ("locked" in text or "busy" in text):
                    raise
                if attempt == RETRIES:
                    raise StorageUnavailable(
                        "Kho thẻ đang bận hoặc không ghi được. Dữ liệu cũ vẫn an toàn, "
                        "hãy thử lại sau ít giây."
                    ) from None
                self.sleep(0.05 * 2 ** attempt)

    @staticmethod
    def _create_schema(db):
        db.execute(
            "CREATE TABLE IF NOT EXISTS srs_cards ("
            "card_id TEXT PRIMARY KEY, learner_id TEXT NOT NULL, word TEXT NOT NULL, "
            "word_key TEXT NOT NULL, sense_key TEXT NOT NULL, meaning TEXT NOT NULL, "
            "collocations TEXT NOT NULL, example TEXT NOT NULL, forms TEXT NOT NULL, "
            "source TEXT NOT NULL, ease REAL NOT NULL, interval INTEGER NOT NULL, "
            "repetitions INTEGER NOT NULL, lapses INTEGER NOT NULL DEFAULT 0, "
            "due_date TEXT NOT NULL, created_at TEXT NOT NULL, last_reviewed TEXT, "
            "UNIQUE (learner_id, word_key, sense_key))"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS srs_reviews ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, card_id TEXT NOT NULL, learner_id TEXT NOT NULL, "
            "reviewed_on TEXT NOT NULL, quality INTEGER NOT NULL, interval_after INTEGER NOT NULL, "
            "ease_after REAL NOT NULL, created_at REAL NOT NULL)"
        )
        db.execute("CREATE INDEX IF NOT EXISTS srs_due ON srs_cards (learner_id, due_date)")

    @staticmethod
    def _card(row) -> dict:
        card = dict(row)
        card["collocations"] = json.loads(card["collocations"])
        card["forms"] = json.loads(card["forms"])
        card.pop("word_key"), card.pop("sense_key")
        return card

    # ---- thao tác -------------------------------------------------------------------------
    def add_card(self, learner_id: str, word: str, meaning: str, example: str,
                 collocations: list[str] | None, forms: list[str] | None, source: str,
                 today: date, unique_word: bool = False) -> dict:
        forms = [f.strip() for f in (forms or []) if f.strip()][:8]
        collocations = [c.strip() for c in (collocations or []) if c.strip()][:6]
        validate_card_fields(word, meaning, example, forms)
        card_id = uuid4().hex[:12]

        def work(db):
            if unique_word:
                # BEGIN IMMEDIATE giữ khoá ghi từ lúc kiểm tra: hai lượt thêm đồng thời không thể
                # cùng thấy "chưa có" rồi cùng chèn.
                db.execute("BEGIN IMMEDIATE")
                existing = db.execute(
                    "SELECT * FROM srs_cards WHERE learner_id=? AND word_key=? "
                    "ORDER BY rowid LIMIT 1", (learner_id, normalize(word))).fetchone()
                if existing:
                    raise DuplicateCardError(self._card(existing))
            try:
                db.execute(
                    "INSERT INTO srs_cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (card_id, learner_id, word.strip(), normalize(word), normalize(meaning),
                     meaning.strip(), json.dumps(collocations, ensure_ascii=False),
                     example.strip(), json.dumps(forms, ensure_ascii=False), source[:30],
                     CardState().ease, 0, 0, 0, today.isoformat(), today.isoformat(), None),
                )
            except sqlite3.IntegrityError:
                row = db.execute(
                    "SELECT * FROM srs_cards WHERE learner_id=? AND word_key=? AND sense_key=?",
                    (learner_id, normalize(word), normalize(meaning)),
                ).fetchone()
                raise DuplicateCardError(self._card(row)) from None
            return self._card(db.execute(
                "SELECT * FROM srs_cards WHERE card_id=?", (card_id,)).fetchone())

        return self._run(work)

    def get_card(self, learner_id: str, card_id: str) -> dict:
        def work(db):
            row = db.execute("SELECT * FROM srs_cards WHERE learner_id=? AND card_id=?",
                             (learner_id, card_id)).fetchone()
            if not row:
                raise CardNotFound("Không tìm thấy thẻ này của bạn.")
            return self._card(row)

        return self._run(work)

    def find_by_word(self, learner_id: str, word: str) -> dict | None:
        def work(db):
            row = db.execute(
                "SELECT * FROM srs_cards WHERE learner_id=? AND word_key=? "
                "ORDER BY rowid LIMIT 1", (learner_id, normalize(word))).fetchone()
            return self._card(row) if row else None

        return self._run(work)

    def get_due(self, learner_id: str, on: date, limit: int | None = None) -> list[dict]:
        def work(db):
            rows = db.execute(
                "SELECT * FROM srs_cards WHERE learner_id=? AND due_date<=? "
                "ORDER BY due_date, created_at, card_id" + (" LIMIT ?" if limit else ""),
                (learner_id, on.isoformat()) + ((limit,) if limit else ()),
            ).fetchall()
            return [self._card(r) for r in rows]

        return self._run(work)

    def review(self, learner_id: str, card_id: str, quality: int, on: date) -> dict:
        def work(db):
            row = db.execute("SELECT * FROM srs_cards WHERE learner_id=? AND card_id=?",
                             (learner_id, card_id)).fetchone()
            if not row:
                raise CardNotFound("Không tìm thấy thẻ này của bạn.")
            state = next_state(CardState(row["ease"], row["interval"], row["repetitions"]),
                               quality)
            due = due_date(on, state).isoformat()
            lapses = row["lapses"] + (1 if quality < 3 else 0)
            db.execute(
                "UPDATE srs_cards SET ease=?, interval=?, repetitions=?, lapses=?, due_date=?, "
                "last_reviewed=? WHERE card_id=?",
                (state.ease, state.interval, state.repetitions, lapses, due, on.isoformat(),
                 card_id),
            )
            db.execute(
                "INSERT INTO srs_reviews (card_id, learner_id, reviewed_on, quality, "
                "interval_after, ease_after, created_at) VALUES (?,?,?,?,?,?,?)",
                (card_id, learner_id, on.isoformat(), quality, state.interval, state.ease,
                 time.time()),
            )
            return self._card(db.execute(
                "SELECT * FROM srs_cards WHERE card_id=?", (card_id,)).fetchone())

        return self._run(work)

    def record_flashcard_review(self, learner_id: str, card_id: str, rating: str, on: date) -> dict:
        """Mark a card as reviewed in flashcard mode without altering its SM-2 interval/due_date."""
        quality_map = {"easy": 5, "medium": 4, "hard": 2, "known": 5}
        quality = quality_map.get(rating, 4)

        def work(db):
            row = db.execute(
                "SELECT * FROM srs_cards WHERE card_id=? AND learner_id=?",
                (card_id, learner_id),
            ).fetchone()
            if not row:
                raise CardNotFound("Không tìm thấy thẻ này của bạn.")
            db.execute(
                "UPDATE srs_cards SET last_reviewed=? WHERE card_id=?",
                (on.isoformat(), card_id),
            )
            db.execute(
                "INSERT INTO srs_reviews (card_id, learner_id, reviewed_on, quality, "
                "interval_after, ease_after, created_at) VALUES (?,?,?,?,?,?,?)",
                (card_id, learner_id, on.isoformat(), quality, row["interval"], row["ease"],
                 time.time()),
            )
            return self._card(db.execute(
                "SELECT * FROM srs_cards WHERE card_id=?", (card_id,)).fetchone())

        return self._run(work)

    def list_cards(self, learner_id: str) -> list[dict]:
        def work(db):
            rows = db.execute("SELECT * FROM srs_cards WHERE learner_id=? "
                              "ORDER BY due_date, created_at", (learner_id,)).fetchall()
            return [self._card(r) for r in rows]

        return self._run(work)

    def delete_card(self, learner_id: str, card_id: str) -> None:
        def work(db):
            cur = db.execute("DELETE FROM srs_cards WHERE learner_id=? AND card_id=?",
                             (learner_id, card_id))
            if not cur.rowcount:
                raise CardNotFound("Không tìm thấy thẻ này của bạn.")
            db.execute("DELETE FROM srs_reviews WHERE learner_id=? AND card_id=?",
                       (learner_id, card_id))

        self._run(work)

    def delete_learner(self, learner_id: str) -> int:
        """Remove all cards and review history of the learner; returns the number of cards."""
        def work(db):
            cards = db.execute("DELETE FROM srs_cards WHERE learner_id=?", (learner_id,)).rowcount
            db.execute("DELETE FROM srs_reviews WHERE learner_id=?", (learner_id,))
            return cards

        return self._run(work)

    def stats(self, learner_id: str, on: date) -> dict:
        def work(db):
            one = lambda sql, *args: db.execute(sql, args).fetchone()[0]  # noqa: E731
            iso = on.isoformat()
            return {
                "total": one("SELECT COUNT(*) FROM srs_cards WHERE learner_id=?", learner_id),
                "due": one("SELECT COUNT(*) FROM srs_cards WHERE learner_id=? AND due_date<=?",
                           learner_id, iso),
                "new": one("SELECT COUNT(*) FROM srs_cards WHERE learner_id=? AND repetitions=0 "
                           "AND last_reviewed IS NULL", learner_id),
                "reviewed": one("SELECT COUNT(*) FROM srs_cards WHERE learner_id=? "
                                "AND last_reviewed IS NOT NULL", learner_id),
                "mature": one("SELECT COUNT(*) FROM srs_cards WHERE learner_id=? "
                              "AND interval>=21", learner_id),
                "reviews_total": one("SELECT COUNT(*) FROM srs_reviews WHERE learner_id=?",
                                     learner_id),
                "reviews_today": one("SELECT COUNT(*) FROM srs_reviews WHERE learner_id=? "
                                     "AND reviewed_on=?", learner_id, iso),
                "lapses": one("SELECT COALESCE(SUM(lapses),0) FROM srs_cards WHERE learner_id=?",
                              learner_id),
            }

        return self._run(work)
