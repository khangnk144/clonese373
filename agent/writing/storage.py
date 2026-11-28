"""SQLite persistence for Writing attempts (same demo retention as agent.storage)."""

import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from agent.config import ROOT
from agent.writing.models import WritingAttempt

RETENTION_SECONDS = 7 * 86400


class AttemptDeleted(ValueError):
    pass


class AttemptNotFound(ValueError):
    pass


class WritingStore:
    def __init__(self, path: Path | None = None):
        self.path = path or ROOT / "runtime" / "writing.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS attempts "
                "(id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at REAL NOT NULL)"
            )
            db.execute("DELETE FROM attempts WHERE updated_at < ?",
                       (time.time() - RETENTION_SECONDS,))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            with db:
                yield db

    def _trace_saved(self, attempt, trace):
        if trace:
            trace.emit("tool_completed", tool="save_attempt", scope="current_attempt",
                       arguments={"attempt_id": attempt.attempt_id, "status": attempt.status},
                       result={"saved": True})

    def create(self, attempt: WritingAttempt, trace=None):
        with self.connect() as db:
            db.execute("INSERT INTO attempts VALUES (?, ?, ?)",
                       (attempt.attempt_id, attempt.model_dump_json(), time.time()))
        self._trace_saved(attempt, trace)

    def save(self, attempt: WritingAttempt, trace=None):
        """Update only: an attempt deleted while a run was in flight must stay deleted."""
        with self.connect() as db:
            updated = db.execute(
                "UPDATE attempts SET payload=?, updated_at=? WHERE id=?",
                (attempt.model_dump_json(), time.time(), attempt.attempt_id)).rowcount
        if not updated:
            raise AttemptDeleted("Bài viết đã bị xóa trong lúc chấm; đã dừng và không lưu lại.")
        self._trace_saved(attempt, trace)

    def get(self, attempt_id: str) -> WritingAttempt:
        with self.connect() as db:
            row = db.execute("SELECT payload FROM attempts WHERE id=?", (attempt_id,)).fetchone()
        if not row:
            raise AttemptNotFound("Không tìm thấy bài viết local này.")
        return WritingAttempt.model_validate_json(row[0])

    def list(self) -> list[tuple[WritingAttempt, float]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT payload, updated_at FROM attempts ORDER BY updated_at DESC").fetchall()
        return [(WritingAttempt.model_validate_json(payload), at) for payload, at in rows]

    def delete(self, attempt_id: str):
        with self.connect() as db:
            db.execute("DELETE FROM attempts WHERE id=?", (attempt_id,))

    def delete_by_ids(self, ids) -> int:
        """Delete these attempts; returns how many existed."""
        with self.connect() as db:
            return sum(db.execute("DELETE FROM attempts WHERE id=?", (i,)).rowcount for i in ids)
