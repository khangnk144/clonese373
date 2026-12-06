"""Shared builders for the UC-10 tests: seeded temp stores with a fixed clock (no fastapi,
no langgraph needed)."""

import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from agent.audit import AuditLog
from agent.auth import AuthStore
from agent.progress.store import ProgressStore
from agent.reports.store import ReportStore
from agent.reports.weeks import REPORT_TZ, parse_week

ROOT = Path(__file__).resolve().parents[1]
ACCOUNTS = ROOT / "data" / "demo" / "accounts.json"
HISTORY = ROOT / "data" / "demo" / "history.json"
# Wednesday 2026-11-25 12:00 (UTC+7): the demo history is seeded relative to this instant.
NOW = datetime(2026, 11, 25, 12, tzinfo=REPORT_TZ).timestamp()
WEEK = parse_week(None, NOW)  # Monday 2026-11-23
_TEMPLATE: list[Path] = []


def auth_template() -> Path:
    """Hashing 8 passwords is slow: seed once per process, then copy the file."""
    if not _TEMPLATE:
        path = Path(tempfile.mkdtemp(prefix="reports-auth-")) / "auth.sqlite3"
        AuthStore(path).seed_from_file(ACCOUNTS, "Demo@2026")
        _TEMPLATE.append(path)
    return _TEMPLATE[0]


class Env:
    def __init__(self, tmp_path: Path):
        db = tmp_path / "auth.sqlite3"
        shutil.copy(auth_template(), db)
        self.tmp_path = tmp_path
        self.clock = [NOW]
        self.auth = AuthStore(db)
        self.audit = AuditLog(tmp_path / "audit.sqlite3")
        self.progress = ProgressStore(tmp_path / "progress.sqlite3", clock=lambda: self.clock[0])
        self.progress.seed_from_file(HISTORY, now=NOW)
        self.reports = ReportStore(tmp_path / "reports.sqlite3", clock=lambda: self.clock[0])

    def principal(self, user_id: str):
        return self.auth.principal_for(self.auth.get_user(user_id))

    def now(self) -> float:
        return self.clock[0]
