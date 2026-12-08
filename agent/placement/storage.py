"""SQLite persistence for placement attempts.

The LangGraph checkpointer (SqliteSaver) holds the whole workflow state, thread_id = attempt_id.
The `placement_attempts` table holds only what the checkpointer does not: ownership, the
one-active-attempt rule and the stored responses used for request_id replay."""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from agent.config import ROOT

RETENTION_SECONDS = 7 * 86400


class PlacementStore:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or ROOT / "runtime" / "placement.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # The saver serialises its own access with a lock, so one shared connection is safe.
        self._conn = sqlite3.connect(self.path, check_same_thread=False, timeout=10)
        self.checkpointer = SqliteSaver(self._conn)
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS placement_attempts (id TEXT PRIMARY KEY, "
                "learner_id TEXT NOT NULL, active INTEGER NOT NULL, start_request TEXT, "
                "last_request TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL)")
            expired = [row[0] for row in db.execute(
                "SELECT id FROM placement_attempts WHERE updated_at < ?",
                (time.time() - RETENTION_SECONDS,))]
        for attempt_id in expired:
            self.delete(attempt_id)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            with db:
                yield db

    def close(self):
        self._conn.close()

    def create(self, attempt_id: str, learner_id: str):
        now = time.time()
        with self.connect() as db:
            db.execute("INSERT INTO placement_attempts VALUES (?, ?, 1, NULL, NULL, ?, ?)",
                       (attempt_id, learner_id, now, now))

    def get(self, attempt_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT id, learner_id, active, start_request, last_request "
                             "FROM placement_attempts WHERE id=?", (attempt_id,)).fetchone()
        if not row:
            return None
        return {"attempt_id": row[0], "learner_id": row[1], "active": bool(row[2]),
                "start_request": json.loads(row[3]) if row[3] else None,
                "last_request": json.loads(row[4]) if row[4] else None}

    def active_for(self, learner_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT id FROM placement_attempts WHERE learner_id=? AND active=1 "
                             "ORDER BY created_at DESC LIMIT 1", (learner_id,)).fetchone()
        return self.get(row[0]) if row else None

    def record(self, attempt_id: str, *, active: bool, last_request: dict | None = None,
               start_request: dict | None = None):
        """Update only; the stored request replaces the previous one."""
        sets, values = ["active=?", "updated_at=?"], [int(active), time.time()]
        for column, value in (("last_request", last_request), ("start_request", start_request)):
            if value is not None:
                sets.append(f"{column}=?")
                values.append(json.dumps(value, ensure_ascii=False))
        with self.connect() as db:
            db.execute(f"UPDATE placement_attempts SET {', '.join(sets)} WHERE id=?",
                       (*values, attempt_id))

    def ids_for(self, learner_id: str) -> list[str]:
        with self.connect() as db:
            return [row[0] for row in db.execute(
                "SELECT id FROM placement_attempts WHERE learner_id=?", (learner_id,))]

    def transfer_owner(self, attempt_id: str, from_learner_id: str, to_learner_id: str) -> bool:
        with self.connect() as db:
            cur = db.execute(
                "UPDATE placement_attempts SET learner_id=?, updated_at=? WHERE id=? AND learner_id=?",
                (to_learner_id, time.time(), attempt_id, from_learner_id),
            )
            return cur.rowcount > 0

    def delete(self, attempt_id: str):
        with self.connect() as db:
            db.execute("DELETE FROM placement_attempts WHERE id=?", (attempt_id,))
        self.checkpointer.delete_thread(attempt_id)
