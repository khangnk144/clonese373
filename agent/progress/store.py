"""SQLite gradebook (stdlib + pydantic): score records with teacher review, weekly targets and
learning activity. Records older than RETENTION_DAYS are deleted when the store opens."""

import json
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path

from agent.config import ROOT
from agent.progress.models import (
    ACTIVITY_KINDS,
    CONFIDENCES,
    REVIEW_REASONS,
    REVIEW_STATUSES,
    REVIEWED_SKILLS,
    SKILLS,
    TASKS,
    UCS,
    Activity,
    NewScore,
    ScoreRecord,
)
from agent.progress.review_rules import band_source, needs_review, visible_band

RETENTION_DAYS = 365
DAY = 86400
__all__ = ["ProgressStore", "RecordNotFound", "ReviewConflict", "RETENTION_DAYS", "band_source",
           "visible_band"]


class RecordNotFound(LookupError):
    pass


class ReviewConflict(RuntimeError):
    """The record is not pending (already reviewed, or never needed review)."""


def _ts(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.timestamp()
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day).timestamp()
    return float(value)


def _check_band(band, name="band") -> float:
    if isinstance(band, bool) or not isinstance(band, int | float):
        raise ValueError(f"{name} phải là số.")
    if not 0 <= band <= 9 or (band * 2) % 1 != 0:
        raise ValueError(f"{name} phải là bội số của 0.5 trong khoảng 0–9.")
    return float(band)


def _check_in(value, allowed, name):
    if value not in allowed:
        raise ValueError(f"{name} không hợp lệ: {value!r}.")


class ProgressStore:
    visible_band = staticmethod(visible_band)
    band_source = staticmethod(band_source)

    def __init__(self, path: Path | None = None, clock=time.time):
        self.path = Path(path or ROOT / "runtime" / "progress.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with self.connect() as db:
            db.executescript(
                "CREATE TABLE IF NOT EXISTS score_records (record_id TEXT PRIMARY KEY, "
                "learner_id TEXT NOT NULL, skill TEXT NOT NULL, uc TEXT NOT NULL, "
                "attempt_ref TEXT NOT NULL, task TEXT, task_key TEXT NOT NULL, "
                "ai_band REAL NOT NULL, criteria TEXT, flags TEXT NOT NULL, confidence TEXT, "
                "weaknesses TEXT NOT NULL, review_status TEXT NOT NULL, review_reason TEXT, "
                "teacher_band REAL, reviewed_by TEXT, reviewed_at REAL, teacher_note TEXT, "
                "simulated INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, "
                "UNIQUE (uc, attempt_ref, skill, task_key));"
                "CREATE INDEX IF NOT EXISTS records_by_learner ON score_records "
                "(learner_id, skill, created_at);"
                "CREATE INDEX IF NOT EXISTS records_pending ON score_records (review_status);"
                "CREATE TABLE IF NOT EXISTS weekly_targets (learner_id TEXT PRIMARY KEY, "
                "targets TEXT NOT NULL, set_by TEXT, updated_at REAL NOT NULL);"
                "CREATE TABLE IF NOT EXISTS activities (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "learner_id TEXT NOT NULL, kind TEXT NOT NULL, count INTEGER NOT NULL, "
                "at REAL NOT NULL, seed_key TEXT UNIQUE);"
                "CREATE INDEX IF NOT EXISTS activities_by_learner ON activities (learner_id, at);"
            )
            cutoff = self.clock() - RETENTION_DAYS * DAY
            db.execute("DELETE FROM score_records WHERE created_at < ?", (cutoff,))
            db.execute("DELETE FROM activities WHERE at < ?", (cutoff,))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    @staticmethod
    def _record(row) -> ScoreRecord:
        data = {key: row[key] for key in row.keys() if key != "task_key"}
        data["criteria"] = json.loads(data["criteria"]) if data["criteria"] else None
        data["flags"] = json.loads(data["flags"])
        data["weaknesses"] = json.loads(data["weaknesses"])
        data["simulated"] = bool(data["simulated"])
        return ScoreRecord(**data)

    # ---- records ----------------------------------------------------------------------
    def _validate(self, skill, uc, task, confidence, band):
        _check_in(skill, SKILLS, "skill")
        _check_in(uc, UCS, "uc")
        if task is not None:
            _check_in(task, TASKS, "task")
        if confidence is not None:
            _check_in(confidence, CONFIDENCES, "confidence")
        _check_band(band, "ai_band")

    def _previous_visible(self, db, learner_id, skill, before, exclude_id=None) -> float | None:
        rows = db.execute(
            "SELECT * FROM score_records WHERE learner_id=? AND skill=? AND created_at<=? "
            "ORDER BY created_at DESC", (learner_id, skill, before)).fetchall()
        for row in rows:
            record = self._record(row)
            if record.record_id != exclude_id and visible_band(record) is not None:
                return visible_band(record)
        return None

    def record_score(self, *, learner_id, skill, uc, attempt_ref, task=None, ai_band,
                     criteria=None, flags=(), confidence=None, weaknesses=(), escalated=False,
                     created_at=None, simulated=False) -> ScoreRecord:
        """Store one score. Idempotent on (uc, attempt_ref, skill, task): a repeat returns the
        existing record unchanged."""
        self._validate(skill, uc, task, confidence, ai_band)
        created = _ts(created_at) or self.clock()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT * FROM score_records WHERE uc=? AND attempt_ref=? AND skill=? AND "
                "task_key=?", (uc, attempt_ref, skill, task or "")).fetchone()
            if existing:
                return self._record(existing)
            new = NewScore(skill=skill, ai_band=float(ai_band), flags=list(flags),
                           confidence=confidence, escalated=escalated)
            reason = needs_review(
                new, self._previous_visible(db, learner_id, skill, created))
            record_id = uuid.uuid4().hex
            db.execute(
                "INSERT INTO score_records (record_id, learner_id, skill, uc, attempt_ref, task, "
                "task_key, ai_band, criteria, flags, confidence, weaknesses, review_status, "
                "review_reason, simulated, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (record_id, learner_id, skill, uc, attempt_ref, task, task or "", float(ai_band),
                 json.dumps(criteria) if criteria else None, json.dumps(list(flags)),
                 confidence, json.dumps(list(weaknesses)),
                 "pending" if reason else "not_required", reason, int(simulated), created))
            row = db.execute("SELECT * FROM score_records WHERE record_id=?",
                             (record_id,)).fetchone()
        return self._record(row)

    def get_record(self, record_id: str) -> ScoreRecord:
        with self.connect() as db:
            row = db.execute("SELECT * FROM score_records WHERE record_id=?",
                             (record_id,)).fetchone()
        if not row:
            raise RecordNotFound(record_id)
        return self._record(row)

    def find(self, uc, attempt_ref, skill=None, task=None) -> list[ScoreRecord]:
        """Records of one attempt (any learner), optionally narrowed by skill and task.
        `task=None` matches every task; use list_records for per-learner history."""
        sql, args = "SELECT * FROM score_records WHERE uc=? AND attempt_ref=?", [uc, attempt_ref]
        if skill is not None:
            sql += " AND skill=?"
            args.append(skill)
        if task is not None:
            sql += " AND task_key=?"
            args.append(task)
        with self.connect() as db:
            rows = db.execute(sql + " ORDER BY created_at, rowid", args).fetchall()
        return [self._record(row) for row in rows]

    def find_one(self, uc, attempt_ref, skill=None, task=None) -> ScoreRecord | None:
        """The first (oldest) record of one attempt, or None. Same filters as `find`."""
        records = self.find(uc, attempt_ref, skill=skill, task=task)
        return records[0] if records else None

    def list_records(self, learner_id, *, since=None, until=None, skill=None) -> list[ScoreRecord]:
        """Oldest first. `since`/`until`: epoch seconds, datetime or date (inclusive)."""
        sql, args = "SELECT * FROM score_records WHERE learner_id=?", [learner_id]
        if since is not None:
            sql += " AND created_at>=?"
            args.append(_ts(since))
        if until is not None:
            sql += " AND created_at<=?"
            args.append(_ts(until))
        if skill is not None:
            sql += " AND skill=?"
            args.append(skill)
        with self.connect() as db:
            rows = db.execute(sql + " ORDER BY created_at, rowid", args).fetchall()
        return [self._record(row) for row in rows]

    def pending_for_learners(self, learner_ids) -> list[ScoreRecord]:
        ids = list(learner_ids)
        if not ids:
            return []
        with self.connect() as db:
            rows = db.execute(
                f"SELECT * FROM score_records WHERE review_status='pending' AND learner_id IN "
                f"({','.join('?' * len(ids))}) ORDER BY created_at, rowid", ids).fetchall()
        return [self._record(row) for row in rows]

    @staticmethod
    def _snapshot(record: ScoreRecord) -> dict:
        return {"review_status": record.review_status, "visible_band": visible_band(record),
                "ai_band": record.ai_band, "teacher_band": record.teacher_band}

    def apply_review(self, record_id, *, decision, reviewer_id, teacher_band=None,
                     note=None) -> tuple[dict, dict]:
        """Resolve a pending record. Returns (old, new) snapshots for the audit log."""
        status = {"approve": "approved", "adjust": "adjusted", "reject": "rejected"}.get(decision)
        if status is None:
            raise ValueError("decision phải là approve, adjust hoặc reject.")
        if decision == "adjust":
            teacher_band = _check_band(teacher_band, "teacher_band")
        else:
            teacher_band = None
        if note is not None:
            note = str(note).strip()[:1000] or None
        old = self.get_record(record_id)
        with self.connect() as db:
            changed = db.execute(
                "UPDATE score_records SET review_status=?, teacher_band=?, reviewed_by=?, "
                "reviewed_at=?, teacher_note=? WHERE record_id=? AND review_status='pending'",
                (status, teacher_band, reviewer_id, self.clock(), note, record_id)).rowcount
        if not changed:
            raise ReviewConflict("Điểm này không còn ở trạng thái chờ duyệt.")
        return self._snapshot(old), self._snapshot(self.get_record(record_id))

    # ---- targets and activity ---------------------------------------------------------
    def set_weekly_targets(self, learner_id: str, targets: dict, set_by: str) -> None:
        for key, value in targets.items():
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"Mục tiêu {key} phải là số nguyên không âm.")
        with self.connect() as db:
            db.execute(
                "INSERT INTO weekly_targets VALUES (?, ?, ?, ?) ON CONFLICT(learner_id) DO UPDATE "
                "SET targets=excluded.targets, set_by=excluded.set_by, "
                "updated_at=excluded.updated_at",
                (learner_id, json.dumps(targets), set_by, self.clock()))

    def get_weekly_targets(self, learner_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT targets FROM weekly_targets WHERE learner_id=?",
                             (learner_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def record_activity(self, learner_id: str, kind: str, count: int = 1, at=None) -> None:
        _check_in(kind, ACTIVITY_KINDS, "kind")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("count phải là số nguyên dương.")
        with self.connect() as db:
            db.execute("INSERT INTO activities (learner_id, kind, count, at) VALUES (?,?,?,?)",
                       (learner_id, kind, count, _ts(at) or self.clock()))

    def activities(self, learner_id, since=None, until=None) -> list[Activity]:
        sql, args = "SELECT learner_id, kind, count, at FROM activities WHERE learner_id=?", \
            [learner_id]
        if since is not None:
            sql += " AND at>=?"
            args.append(_ts(since))
        if until is not None:
            sql += " AND at<=?"
            args.append(_ts(until))
        with self.connect() as db:
            rows = db.execute(sql + " ORDER BY at, id", args).fetchall()
        return [Activity(**dict(row)) for row in rows]

    # ---- deletion ---------------------------------------------------------------------
    def delete_learner(self, learner_id: str) -> int:
        """Remove every row about the learner; returns the number of rows removed."""
        removed = 0
        with self.connect() as db:
            for table in ("score_records", "weekly_targets", "activities"):
                removed += db.execute(f"DELETE FROM {table} WHERE learner_id=?",
                                      (learner_id,)).rowcount
        return removed

    def counts(self, learner_id: str) -> dict:
        with self.connect() as db:
            return {table: db.execute(f"SELECT COUNT(*) FROM {table} WHERE learner_id=?",
                                      (learner_id,)).fetchone()[0]
                    for table in ("score_records", "weekly_targets", "activities")}

    # ---- seed -------------------------------------------------------------------------
    def seed_from_file(self, path, *, now=None) -> int:
        """Load data/demo/history.json (simulated learners). Idempotent: records are keyed by
        `record_id`, activities by their position in the file, targets are only set when the
        learner has none (teacher edits survive a reseed). Returns the rows newly inserted."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        base = _ts(now) or self.clock()
        inserted = 0
        with self.connect() as db:
            for learner_id, targets in data.get("weekly_targets", {}).items():
                inserted += db.execute(
                    "INSERT OR IGNORE INTO weekly_targets VALUES (?, ?, ?, ?)",
                    (learner_id, json.dumps(targets), "seed", base)).rowcount
            for index, item in enumerate(data.get("activities", [])):
                _check_in(item["kind"], ACTIVITY_KINDS, "kind")
                at = base + item.get("day_offset", 0) * DAY
                inserted += db.execute(
                    "INSERT OR IGNORE INTO activities (learner_id, kind, count, at, seed_key) "
                    "VALUES (?,?,?,?,?)",
                    (item["learner_id"], item["kind"], item.get("count", 1), at,
                     f"seed:{index}:{item['learner_id']}:{item['kind']}")).rowcount
            for item in data.get("records", []):
                inserted += self._seed_record(db, item, base)
        return inserted

    def _seed_record(self, db, item: dict, base: float) -> int:
        skill, status = item["skill"], item.get("review_status", "not_required")
        self._validate(skill, item["uc"], item.get("task"), item.get("confidence"),
                       item["ai_band"])
        _check_in(status, REVIEW_STATUSES, "review_status")
        reason = item.get("review_reason")
        if reason is not None:
            _check_in(reason, REVIEW_REASONS, "review_reason")
        if status != "not_required" and skill not in REVIEWED_SKILLS:
            raise ValueError("Chỉ writing/speaking mới có trạng thái duyệt.")
        teacher_band = item.get("teacher_band")
        if teacher_band is not None:
            _check_band(teacher_band, "teacher_band")
        review_offset = item.get("review_day_offset")
        reviewed_at = base + review_offset * DAY if review_offset is not None else None
        task = item.get("task")
        return db.execute(
            "INSERT OR IGNORE INTO score_records (record_id, learner_id, skill, uc, attempt_ref, "
            "task, task_key, ai_band, criteria, flags, confidence, weaknesses, review_status, "
            "review_reason, teacher_band, reviewed_by, reviewed_at, teacher_note, simulated, "
            "created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?)",
            (item["record_id"], item["learner_id"], skill, item["uc"], item["record_id"], task,
             task or "", float(item["ai_band"]),
             json.dumps(item["criteria"]) if item.get("criteria") else None,
             json.dumps(item.get("flags", [])), item.get("confidence"),
             json.dumps(item.get("weaknesses", [])), status, reason, teacher_band,
             item.get("reviewed_by"), reviewed_at, item.get("teacher_note"),
             base + item.get("day_offset", 0) * DAY)).rowcount
