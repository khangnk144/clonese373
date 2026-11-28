"""SQLite persistence for panel runs (`runtime/panel.sqlite3`, same style as WritingStore)."""

import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from agent.config import ROOT
from agent.panel.models import PanelRun

RETENTION_SECONDS = 7 * 86400


class RunDeleted(ValueError):
    pass


class RunNotFound(ValueError):
    pass


class PanelStore:
    def __init__(self, path: Path | None = None):
        self.path = path or ROOT / "runtime" / "panel.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs "
                       "(id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at REAL NOT NULL)")
            db.execute("DELETE FROM runs WHERE updated_at < ?", (time.time() - RETENTION_SECONDS,))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            with db:
                yield db

    def create(self, run: PanelRun):
        with self.connect() as db:
            db.execute("INSERT INTO runs VALUES (?, ?, ?)",
                       (run.run_id, run.model_dump_json(), time.time()))

    def save(self, run: PanelRun):
        """Update only: a run deleted while in flight must stay deleted."""
        with self.connect() as db:
            updated = db.execute("UPDATE runs SET payload=?, updated_at=? WHERE id=?",
                                 (run.model_dump_json(), time.time(), run.run_id)).rowcount
        if not updated:
            raise RunDeleted("Lượt chấm hội đồng đã bị xóa trong lúc chạy; không lưu lại.")

    def get(self, run_id: str) -> PanelRun:
        with self.connect() as db:
            row = db.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise RunNotFound("Không tìm thấy lượt chấm hội đồng này.")
        return PanelRun.model_validate_json(row[0])

    def list(self) -> list[tuple[PanelRun, float]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT payload, updated_at FROM runs ORDER BY updated_at DESC").fetchall()
        return [(PanelRun.model_validate_json(payload), at) for payload, at in rows]

    def delete(self, run_id: str):
        with self.connect() as db:
            db.execute("DELETE FROM runs WHERE id=?", (run_id,))
