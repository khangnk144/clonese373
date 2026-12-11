"""Append-only audit log (SQLite, stdlib + pydantic). Values hold bands/statuses only, never
learner text. The sole removal path is `delete_learner_entries` ("delete my data"), which
leaves a tombstone entry."""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from pydantic import BaseModel

from agent.config import ROOT

ACTIONS = (
    "login", "login_failed", "logout", "view_report", "view_attempt", "view_records",
    "review_approve", "review_adjust", "review_reject", "publish_report", "delete_data",
    "access_denied", "register", "mcp_call",
)


class AuditEntry(BaseModel):
    id: int
    at: float
    actor_id: str | None
    actor_role: str | None
    action: str
    target_learner_id: str | None = None
    resource_kind: str | None = None
    resource_id: str | None = None
    old_value: object = None
    new_value: object = None
    outcome: str = "allowed"
    reason: str | None = None


def _dump(value) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, default=str)


def _load(text):
    return None if text is None else json.loads(text)


class AuditLog:
    def __init__(self, path: Path | None = None, clock=time.time):
        self.path = Path(path or ROOT / "runtime" / "audit.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "at REAL NOT NULL, actor_id TEXT, actor_role TEXT, action TEXT NOT NULL, "
                "target_learner_id TEXT, resource_kind TEXT, resource_id TEXT, old_value TEXT, "
                "new_value TEXT, outcome TEXT NOT NULL, reason TEXT)")
            db.execute("CREATE INDEX IF NOT EXISTS audit_target ON audit_log "
                       "(target_learner_id, at)")

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            with db:
                yield db

    def record(self, *, actor_id, actor_role, action, target_learner_id=None,
               resource_kind=None, resource_id=None, old_value=None, new_value=None,
               outcome="allowed", reason=None) -> int:
        with self.connect() as db:
            cur = db.execute(
                "INSERT INTO audit_log (at, actor_id, actor_role, action, target_learner_id, "
                "resource_kind, resource_id, old_value, new_value, outcome, reason) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (self.clock(), actor_id, actor_role, action, target_learner_id, resource_kind,
                 resource_id, _dump(old_value), _dump(new_value), outcome, reason))
            return cur.lastrowid

    def query(self, *, actor_id=None, target_learner_ids=None, limit=200) -> list[AuditEntry]:
        """Newest first. `target_learner_ids=[]` matches nothing."""
        where, args = [], []
        if actor_id is not None:
            where.append("actor_id=?")
            args.append(actor_id)
        if target_learner_ids is not None:
            ids = list(target_learner_ids)
            where.append(f"target_learner_id IN ({','.join('?' * len(ids))})" if ids else "0")
            args.extend(ids)
        sql = "SELECT * FROM audit_log"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY id DESC LIMIT ?"
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(sql, (*args, max(1, int(limit)))).fetchall()
        return [AuditEntry(**{**dict(row), "old_value": _load(row["old_value"]),
                              "new_value": _load(row["new_value"])}) for row in rows]

    def delete_learner_entries(self, learner_id: str) -> int:
        """Remove entries about or by the learner (earlier tombstones stay) and add a tombstone
        `delete_data`. Returns the number of entries removed."""
        with self.connect() as db:
            removed = db.execute(
                "DELETE FROM audit_log WHERE (target_learner_id=? OR actor_id=?) "
                "AND action != 'delete_data'", (learner_id, learner_id)).rowcount
        self.record(actor_id=learner_id, actor_role="learner", action="delete_data",
                    target_learner_id=learner_id, new_value={"audit_entries_removed": removed})
        return removed
