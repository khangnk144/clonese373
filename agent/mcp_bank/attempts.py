"""Read-only adapter over the UC-09 mock exam stores: who owns an attempt, and is a section submitted.

Ownership lives in `resource_owners` (kind `mock_exam`, written by the web layer when a learner
starts an exam) and progress in the `exams` table. Both databases are opened with SQLite
`mode=ro`, so this adapter cannot write, purge or extend retention. Anything it cannot prove
(missing database, unknown id, no recorded owner, e.g. a deployment with AUTH_REQUIRED=0) is a
refusal. UC-01 placement attempts are not covered: their state is a LangGraph checkpoint and
placement never shows an answer key."""

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

ATTEMPT_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
OWNER_KIND = "mock_exam"


def _open_ro(path: Path):
    return closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=10))


class MockAttempts:
    def __init__(self, auth_db: Path, mock_db: Path):
        self.auth_db, self.mock_db = Path(auth_db), Path(mock_db)

    def refusal(self, learner_id: str | None, attempt_id: str, skill: str, item_id: str) -> str | None:
        """None when `learner_id` owns the attempt, its paper holds the item and the section of
        `skill` is submitted; otherwise a reason code (written to the audit log only)."""
        if not learner_id:
            return "no_learner_bound"
        if not ATTEMPT_ID.fullmatch(attempt_id):
            return "attempt_unknown"
        try:
            with _open_ro(self.auth_db) as db:
                owner = db.execute("SELECT learner_id FROM resource_owners WHERE kind=? AND "
                                   "resource_id=?", (OWNER_KIND, attempt_id)).fetchone()
            if owner is None:
                return "attempt_unknown"
            if owner[0] != learner_id:
                return "attempt_not_owned"
            with _open_ro(self.mock_db) as db:
                row = db.execute("SELECT body, paper FROM exams WHERE id=?",
                                 (attempt_id,)).fetchone()
        except sqlite3.Error:
            return "attempt_store_unavailable"
        if row is None:
            return "attempt_unknown"
        body, paper = json.loads(row[0]), json.loads(row[1])
        if item_id not in {q.get("group") for q in paper.get(skill, [])}:
            return "item_not_in_attempt"
        return None if skill in body.get("scores", {}) else "section_not_submitted"
