"""Shared builders for the UC-02 HTTP tests: app wired to temp stores and offline doubles."""

import threading

from fastapi.testclient import TestClient

from agent.provider import ModelError
from agent.srs.store import SrsStore
from agent.storage import Store
from api.server import create_app
from evals import writing_essays as essays
from evals.writing_fixtures import ScriptedWritingModel, make_writing_service

HIDDEN = {"key_features", "topic_keywords", "required_parts", "reference_ids", "author"}


def build(tmp_path, model=None, factory=None):
    service, now = make_writing_service(tmp_path, model)
    app = create_app(
        factory or (lambda: service), Store(tmp_path / "speaking.sqlite3"), tmp_path / "traces",
        lambda: now[0], allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
        writing_service_factory=factory or (lambda: service), writing_store=service.store,
        writing_index_path=service.index.path)
    return TestClient(app, raise_server_exceptions=False), service


def post(client, essay=essays.NORMAL_T2, item=essays.T2_ITEM):
    return client.post("/api/writing/attempts", json={"item_id": item, "essay": essay})


class FailsOnce(ScriptedWritingModel):
    def complete(self, messages, trace):
        if not self.calls:
            self.calls += 1
            raise ModelError("Synthetic timeout")
        return super().complete(messages, trace)


class Gated(FailsOnce):
    """First call fails; the next run blocks inside the model until released."""

    def __init__(self):
        super().__init__()
        self.started, self.release = threading.Event(), threading.Event()

    def complete(self, messages, trace):
        if self.calls:
            self.started.set()
            assert self.release.wait(10)
        return super().complete(messages, trace)


def failed_attempt(client):
    return post(client).json()["attempt"]["attempt_id"]

