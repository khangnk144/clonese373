"""Builders for the UC-10 HTTP tests: auth ON, seeded temp stores, scripted report model."""

from fastapi.testclient import TestClient

from agent.reports.service import ReportService
from agent.srs.store import SrsStore
from agent.storage import Store
from api.server import create_app
from tests.reports_support import NOW, Env

PASSWORD = "Demo@2026"


class ApiEnv(Env):
    def __init__(self, tmp_path, model=None):
        super().__init__(tmp_path)
        self.model = model
        self.service = ReportService(self.reports, self.progress, self.auth, clock=lambda: NOW,
                                     trace_dir=tmp_path / "traces")

        def model_factory():
            if self.model is None:
                raise ValueError("no model configured")
            return self.model

        self.app = create_app(
            None, Store(tmp_path / "speaking.sqlite3"), tmp_path / "traces", lambda: NOW,
            allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
            auth_store=self.auth, audit_log=self.audit, progress_store=self.progress,
            auth_required=True, report_store=self.reports,
            report_service_factory=lambda: self.service, report_model_factory=model_factory)

    def client(self, username=None) -> TestClient:
        client = TestClient(self.app, raise_server_exceptions=False)
        if username:
            response = client.post("/api/auth/login",
                                   json={"username": username, "password": PASSWORD})
            assert response.status_code == 200, response.text
        return client

    def actions(self, **query):
        return [e.action for e in self.audit.query(**query)]
