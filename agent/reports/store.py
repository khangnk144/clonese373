"""SQLite storage of weekly reports (stdlib only). The LangGraph checkpointer lives in the same
file (see `ReportStore.checkpointer`); this table holds what the checkpointer does not: the
status a teacher or learner may look at and the stored report payload.

Status: processing | awaiting_review | ready | published | failed | empty_week.
Reports older than RETENTION_DAYS are deleted when the store opens (like the gradebook)."""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from agent.config import ROOT

RETENTION_DAYS = 365
STATUSES = ("processing", "awaiting_review", "ready", "published", "failed", "empty_week")
OPEN_STATUSES = ("processing", "awaiting_review", "ready")


class ReportNotFound(LookupError):
    pass


class ReportStore:
    def __init__(self, path: Path | None = None, clock=time.time):
        self.path = Path(path or ROOT / "runtime" / "reports.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self._conn = None
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS reports (report_id TEXT PRIMARY KEY, "
                "learner_id TEXT NOT NULL, class_id TEXT, week_start TEXT NOT NULL, "
                "status TEXT NOT NULL, payload TEXT, info TEXT, run_id TEXT NOT NULL, "
                "created_at REAL NOT NULL, updated_at REAL NOT NULL, published_at REAL, "
                "published_by TEXT, UNIQUE (learner_id, week_start))")
            expired = [row[0] for row in db.execute(
                "SELECT report_id FROM reports WHERE created_at < ?",
                (self.clock() - RETENTION_DAYS * 86400,))]
        for report_id in expired:
            self.delete(report_id)

    @property
    def checkpointer(self):
        """LangGraph SqliteSaver on the same file (imported lazily: needs langgraph)."""
        if self._conn is None:
            from langgraph.checkpoint.sqlite import SqliteSaver

            self._conn = sqlite3.connect(self.path, check_same_thread=False, timeout=10)
            self._saver = SqliteSaver(self._conn)
        return self._saver

    def close(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    @staticmethod
    def _row(row) -> dict:
        data = dict(row)
        data["payload"] = json.loads(data["payload"]) if data["payload"] else None
        data["info"] = json.loads(data["info"]) if data["info"] else {}
        return data

    def create(self, report_id: str, learner_id: str, class_id: str | None, week_start: str,
               run_id: str) -> dict:
        now = self.clock()
        with self.connect() as db:
            db.execute("INSERT INTO reports (report_id, learner_id, class_id, week_start, "
                       "status, run_id, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                       (report_id, learner_id, class_id, week_start, "processing", run_id,
                        now, now))
        return self.get(report_id)

    def get(self, report_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM reports WHERE report_id=?", (report_id,)).fetchone()
        if not row:
            raise ReportNotFound(report_id)
        return self._row(row)

    def find(self, learner_id: str, week_start: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT * FROM reports WHERE learner_id=? AND week_start=?",
                             (learner_id, week_start)).fetchone()
        return self._row(row) if row else None

    def list_for_learner(self, learner_id: str, *, published_only: bool = False) -> list[dict]:
        sql = "SELECT * FROM reports WHERE learner_id=?"
        if published_only:
            sql += " AND status='published'"
        with self.connect() as db:
            rows = db.execute(sql + " ORDER BY week_start DESC", (learner_id,)).fetchall()
        return [self._row(row) for row in rows]

    def list_for_learners(self, learner_ids, *, status: str | None = None) -> list[dict]:
        ids = list(learner_ids)
        if not ids:
            return []
        sql = f"SELECT * FROM reports WHERE learner_id IN ({','.join('?' * len(ids))})"
        args = list(ids)
        if status:
            sql += " AND status=?"
            args.append(status)
        with self.connect() as db:
            rows = db.execute(sql + " ORDER BY week_start DESC, learner_id", args).fetchall()
        return [self._row(row) for row in rows]

    def awaiting(self, learner_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT * FROM reports WHERE learner_id=? AND "
                              "status='awaiting_review' ORDER BY week_start",
                              (learner_id,)).fetchall()
        return [self._row(row) for row in rows]

    def set_status(self, report_id: str, status: str, *, payload: dict | None = None,
                   info: dict | None = None) -> None:
        if status not in STATUSES:
            raise ValueError(f"Trạng thái báo cáo không hợp lệ: {status!r}.")
        sets, args = ["status=?", "updated_at=?"], [status, self.clock()]
        if payload is not None:
            sets.append("payload=?")
            args.append(json.dumps(payload, ensure_ascii=False))
        if info is not None:
            sets.append("info=?")
            args.append(json.dumps(info, ensure_ascii=False))
        with self.connect() as db:
            changed = db.execute(f"UPDATE reports SET {', '.join(sets)} WHERE report_id=?",
                                 (*args, report_id)).rowcount
        if not changed:
            raise ReportNotFound(report_id)

    def mark_published(self, report_id: str, by: str) -> dict:
        """Only a `ready` report can be published; the payload's status is updated too."""
        row = self.get(report_id)
        if row["status"] != "ready" or not row["payload"]:
            raise ValueError("Chỉ báo cáo ở trạng thái ready mới được xuất bản.")
        payload = {**row["payload"], "status": "published"}
        now = self.clock()
        with self.connect() as db:
            db.execute("UPDATE reports SET status='published', payload=?, published_at=?, "
                       "published_by=?, updated_at=? WHERE report_id=? AND status='ready'",
                       (json.dumps(payload, ensure_ascii=False), now, by, now, report_id))
        return self.get(report_id)

    def delete(self, report_id: str) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM reports WHERE report_id=?", (report_id,))
        try:
            self.checkpointer.delete_thread(report_id)
        except ImportError:  # langgraph not installed: no checkpoints can exist
            pass

    def ids_for(self, learner_id: str) -> list[str]:
        with self.connect() as db:
            return [r[0] for r in db.execute(
                "SELECT report_id FROM reports WHERE learner_id=?", (learner_id,))]

    def delete_learner(self, learner_id: str) -> int:
        ids = self.ids_for(learner_id)
        for report_id in ids:
            self.delete(report_id)
        return len(ids)
