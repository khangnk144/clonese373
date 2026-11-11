import sqlite3
import time

import pytest

from agent.writing.models import WritingAttempt
from agent.writing.storage import AttemptDeleted, WritingStore


def test_store_roundtrip_and_retention(tmp_path):
    path = tmp_path / "w.sqlite3"
    store = WritingStore(path)
    item = {"item_id": "x"}
    for attempt_id in ("old", "new"):
        store.create(WritingAttempt(attempt_id=attempt_id, item_id="x", bank_item=item,
                                  bank_version="v", essay="e", created_at=1.0))
    assert {a.attempt_id for a, _ in store.list()} == {"new", "old"}
    with sqlite3.connect(path) as db:
        db.execute("UPDATE attempts SET updated_at=? WHERE id='old'", (time.time() - 8 * 86400,))
    store = WritingStore(path)  # opening the store purges attempts older than seven days
    assert [a.attempt_id for a, _ in store.list()] == ["new"]
    store.delete("new")
    with pytest.raises(ValueError, match="Không tìm thấy"):
        store.get("new")


def test_save_never_resurrects_a_deleted_attempt(tmp_path):
    store = WritingStore(tmp_path / "w.sqlite3")
    attempt = WritingAttempt(attempt_id="a", item_id="x", bank_item={}, bank_version="v",
                             essay="e", created_at=1.0)
    with pytest.raises(AttemptDeleted):
        store.save(attempt)  # never created
    store.create(attempt)
    store.delete("a")
    with pytest.raises(AttemptDeleted, match="đã bị xóa"):
        store.save(attempt)
    assert store.list() == []
