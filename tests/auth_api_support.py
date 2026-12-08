"""Builders for the login/role/ownership HTTP tests: auth ON, temp stores, offline doubles."""

import shutil
import uuid
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from agent.audit import AuditLog
from agent.auth import AuthStore
from agent.mock_exam import ExamStore
from agent.placement.request_checks import PlacementError
from agent.progress.store import ProgressStore
from agent.srs.store import SrsStore
from api.server import create_app
from evals import writing_essays as essays
from evals.fixtures import make_service
from evals.writing_fixtures import make_writing_service

ACCOUNTS = Path(__file__).resolve().parents[1] / "data" / "demo" / "accounts.json"
PASSWORD = "Demo@2026"
ITEM = "sp-riverside"


def seeded_auth_db(directory: Path) -> Path:
    """Hashing 8 passwords is slow: seed once, then copy the file for every test."""
    path = directory / "auth-template.sqlite3"
    AuthStore(path).seed_from_file(ACCOUNTS, PASSWORD)
    return path


class FakePlacement:
    """Just enough of PlacementService for ownership and delete-my-data."""

    def __init__(self):
        self.attempts = {}
        self.store = SimpleNamespace(get=self._row, transfer_owner=self._transfer)

    def _row(self, attempt_id):
        owner = self.attempts.get(attempt_id)
        return {"attempt_id": attempt_id, "learner_id": owner} if owner else None

    def _transfer(self, attempt_id, from_learner_id, to_learner_id):
        if self.attempts.get(attempt_id) != from_learner_id:
            return False
        self.attempts[attempt_id] = to_learner_id
        return True

    def start(self, learner_id, request_id):
        attempt_id = uuid.uuid4().hex
        self.attempts[attempt_id] = learner_id
        return 201, {"attempt_id": attempt_id}

    def get(self, learner_id, attempt_id):
        if self.attempts.get(attempt_id) != learner_id:
            raise PlacementError(404, "attempt_not_found")
        return {"attempt_id": attempt_id}

    def result(self, learner_id, attempt_id):
        return self.get(learner_id, attempt_id)

    def delete(self, learner_id, attempt_id):
        self.get(learner_id, attempt_id)
        del self.attempts[attempt_id]


class Env:
    def __init__(self, tmp_path, template):
        self.tmp_path = tmp_path
        db = tmp_path / "auth.sqlite3"
        shutil.copy(template, db)
        self.clock = [1_000_000.0]
        self.auth = AuthStore(db, clock=lambda: self.clock[0])
        self.audit = AuditLog(tmp_path / "audit.sqlite3")
        self.progress = ProgressStore(tmp_path / "progress.sqlite3")
        self.srs = SrsStore(tmp_path / "srs.sqlite3")
        self.placement = FakePlacement()
        self.speaking, _ = make_service(tmp_path / "speaking")
        self.writing, _ = make_writing_service(tmp_path / "writing")
        self.exams = ExamStore(tmp_path / "mock.sqlite3", trace_dir=tmp_path / "traces")
        self.app = create_app(
            lambda: self.speaking, self.speaking.store, tmp_path / "traces",
            allowed_hosts=["testserver"], srs_store=self.srs,
            writing_service_factory=lambda: self.writing, writing_store=self.writing.store,
            writing_index_path=self.writing.index.path,
            placement_service_factory=lambda: self.placement,
            auth_store=self.auth, audit_log=self.audit, progress_store=self.progress,
            auth_required=True, exam_store_factory=lambda: self.exams)

    def client(self, username=None, password=PASSWORD) -> TestClient:
        """A fresh cookie jar; logged in when `username` is given."""
        client = TestClient(self.app, raise_server_exceptions=False)
        if username:
            response = client.post("/api/auth/login",
                                   json={"username": username, "password": password})
            assert response.status_code == 200, response.text
        return client

    def actions(self, **query):
        return [e.action for e in self.audit.query(**query)]


def create_speaking(client):
    response = client.post("/api/sessions", json={"item_id": ITEM, "mode": "part1"})
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def create_writing(client):
    response = client.post("/api/writing/attempts",
                           json={"item_id": essays.T2_ITEM, "essay": essays.NORMAL_T2})
    assert response.status_code == 201, response.text
    return response.json()["attempt"]["attempt_id"]


def create_mock(client):
    response = client.post("/api/mock/papers/1")
    assert response.status_code == 200, response.text
    return response.json()["id"]
