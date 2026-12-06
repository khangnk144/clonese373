"""Shared builders for the UC-07 HTTP tests: app wired to temp stores and scripted doubles."""

from fastapi.testclient import TestClient

from agent.srs.store import SrsStore
from agent.storage import Store
from agent.writing.storage import WritingStore
from api.server import create_app
from evals import writing_essays as essays
from evals.panel_fixtures import make_panel_service

HIDDEN = {"key_features", "topic_keywords", "required_parts", "reference_ids", "author"}


def build(tmp_path, factory=None, writing_store=None, **service_kwargs):
    service = make_panel_service(tmp_path, **service_kwargs)
    app = create_app(
        None, Store(tmp_path / "speaking.sqlite3"), tmp_path / "traces", lambda: 1000.0,
        allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
        writing_index_path=service.index.path,
        writing_store=writing_store or WritingStore(tmp_path / "writing.sqlite3"),
        panel_service_factory=factory or (lambda: service), panel_store=service.store)
    return TestClient(app, raise_server_exceptions=False), service


def post(client, essay=essays.NORMAL_T2, item=essays.T2_ITEM, **extra):
    return client.post("/api/panel/runs", json={"item_id": item, "essay": essay, **extra})
