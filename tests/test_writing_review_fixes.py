"""UC-02 review fixes: lazy singletons, retry/delete race, early size guard."""

import pytest
from fastapi.testclient import TestClient
from writing_api_support import build, post

from agent.srs.store import SrsStore
from agent.storage import Store
from agent.writing.models import MAX_ESSAY_CHARS
from agent.writing.storage import WritingStore
from api.server import create_app


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def test_default_writing_store_is_built_once_and_only_on_first_use(tmp_path, monkeypatch):
    built = []

    class CountingStore(WritingStore):
        def __init__(self):
            built.append(1)
            super().__init__(tmp_path / "writing.sqlite3")

    monkeypatch.setattr("api.server.WritingStore", CountingStore)
    app = create_app(allowed_hosts=["testserver"], store=Store(tmp_path / "speaking.sqlite3"),
                     srs_store=SrsStore(tmp_path / "srs.sqlite3"))
    client = TestClient(app)
    assert built == []  # creating the app opens no Writing database
    for _ in range(3):
        assert client.get("/api/writing/attempts/" + "0" * 32).status_code == 404
    assert built == [1]


def test_retry_of_an_attempt_deleted_after_the_route_loaded_it_is_404(tmp_path):
    client, service = build(tmp_path)
    key = post(client).json()["attempt"]["attempt_id"]
    original = service.retry

    def delete_then_retry(attempt_id, callback=None):
        service.store.delete(attempt_id)  # the route already saw the attempt; now it is gone
        return original(attempt_id, callback)

    service.retry = delete_then_retry
    response = client.post(f"/api/writing/attempts/{key}/retry")
    assert response.status_code == 404 and "detail" in response.json()


def test_size_guard_rejects_huge_bodies_early_and_validate_essay_stays_the_authority(tmp_path):
    client, service = build(tmp_path)
    giant = post(client, "a " * (MAX_ESSAY_CHARS + 2000))  # rejected by the request model
    assert giant.status_code == 400 and "không hợp lệ" in giant.json()["detail"]
    over = post(client, "a" * (MAX_ESSAY_CHARS + 1))  # within slack: validate_essay speaks
    assert over.status_code == 400 and str(MAX_ESSAY_CHARS) in over.json()["detail"]
    assert service.store.list() == []
