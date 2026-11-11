import json
import os
import sqlite3

import numpy as np
import pytest

from agent.writing.retrieval import retrieve_descriptors
from agent.writing.vector_store import VectorStore, descriptors_content_hash
from evals.writing_fixtures import HashedBagOfWordsEmbedder, synthetic_chunks

EMBEDDER = HashedBagOfWordsEmbedder()


@pytest.fixture
def store(tmp_path):
    chunks = synthetic_chunks()
    vectors = EMBEDDER.embed_passages([c["text"] for c in chunks])
    db = VectorStore(tmp_path / "index.sqlite3")
    db.replace_all(chunks, vectors, EMBEDDER.name, EMBEDDER.dim, version="testonly")
    return db


def test_info_and_get(store):
    info = store.info()
    assert info == {"count": 72, "embed_model": EMBEDDER.name, "dim": EMBEDDER.dim,
                    "version": "testonly", "descriptors_sha256": ""}
    chunk = store.get("writing:task1:task_achievement:5:testonly")
    assert chunk["band"] == 5 and chunk["test_part"] == "writing_task1"
    assert store.get("missing") is None


def test_filter_never_leaks_other_task_or_criterion(store):
    # The query text names task2/task_response, yet the filter must pin task1 results.
    hits = retrieve_descriptors(
        store, EMBEDDER, test_part="writing_task1", criterion="lexical_resource",
        query="writing_task2 task_response band9", k=4)
    assert len(hits) == 4
    assert {h["test_part"] for h in hits} == {"writing_task1"}
    assert {h["criterion"] for h in hits} == {"lexical_resource"}


def test_band_window_limits_results(store):
    hits = store.search(EMBEDDER.embed_query("descriptor"), test_part="writing_task2",
                        criterion="task_response", band=5, band_window=1, k=10)
    assert sorted(h["band"] for h in hits) == [4, 5, 6]
    assert all("score" in h for h in hits)


def test_ranking_prefers_matching_text(store):
    hits = retrieve_descriptors(
        store, EMBEDDER, test_part="writing_task2", criterion="task_response",
        query="TEST_ONLY writing_task2 task_response band7 descriptor sample", k=2)
    assert hits[0]["band"] == 7 and hits[0]["score"] >= hits[1]["score"]


def test_model_mismatch_demands_rebuild(store):
    class Other(HashedBagOfWordsEmbedder):
        name = "another-model"

    with pytest.raises(RuntimeError, match="dựng lại"):
        retrieve_descriptors(store, Other(), test_part="writing_task1",
                             criterion="task_achievement", query="x")


def test_missing_index_has_clear_error(tmp_path):
    with pytest.raises(RuntimeError, match="Chưa có chỉ mục"):
        VectorStore(tmp_path / "none.sqlite3").info()


def test_replace_all_replaces_and_validates_shape(store):
    with pytest.raises(ValueError, match="không khớp"):
        store.replace_all(synthetic_chunks(), np.zeros((1, 64)), EMBEDDER.name, 64)
    assert store.info()["count"] == 72  # failed replace left the index untouched
    store.replace_all(synthetic_chunks()[:2], np.ones((2, 64)), EMBEDDER.name, 64)
    assert store.info()["count"] == 2


@pytest.mark.parametrize("kwargs,message", [
    ({"test_part": "speaking"}, "test_part"),
    ({"criterion": "task_response"}, "không hợp lệ"),
    ({"query": "  "}, "query"),
    ({"query": "x" * 301}, "query"),
    ({"k": 5}, "k phải"),
    ({"k": 0}, "k phải"),
    ({"band": 10}, "band"),
])
def test_retrieval_argument_validation(store, kwargs, message):
    args = {"test_part": "writing_task1", "criterion": "task_achievement", "query": "q", "k": 2}
    with pytest.raises(ValueError, match=message):
        retrieve_descriptors(store, EMBEDDER, **{**args, **kwargs})


def test_failed_replace_keeps_old_rows_and_meta(store):
    chunks = synthetic_chunks()[:3]
    chunks[2] = {**chunks[2], "chunk_id": chunks[0]["chunk_id"]}  # duplicate primary key
    vectors = EMBEDDER.embed_passages([c["text"] for c in chunks])
    with pytest.raises(sqlite3.IntegrityError):
        store.replace_all(chunks, vectors, "other-model", EMBEDDER.dim)
    assert store.info() == {"count": 72, "embed_model": EMBEDDER.name, "dim": EMBEDDER.dim,
                            "version": "testonly", "descriptors_sha256": ""}


@pytest.mark.parametrize("content", [b"", b"this is not a sqlite database at all" * 20])
def test_empty_or_junk_index_file_gives_rebuild_error(tmp_path, content):
    path = tmp_path / "bad.sqlite3"
    path.write_bytes(content)
    bad = VectorStore(path)
    with pytest.raises(RuntimeError, match="dựng lại"):
        bad.info()
    with pytest.raises(RuntimeError, match="dựng lại"):
        bad.get("x")
    with pytest.raises(RuntimeError, match="dựng lại"):
        bad.search(EMBEDDER.embed_query("q"), test_part="writing_task1", criterion="x")


@pytest.mark.parametrize("k", [0, 11, True])
def test_store_search_validates_k(store, k):
    with pytest.raises(ValueError, match="k phải"):
        store.search(EMBEDDER.embed_query("q"), test_part="writing_task1",
                     criterion="task_achievement", k=k)


@pytest.mark.skipif(os.getenv("RUN_EMBED_TESTS") != "1",
                    reason="set RUN_EMBED_TESTS=1 (downloads the model)")
def test_real_embedder_shape_and_norm():
    from agent.writing.embedder import LocalEmbedder

    real = LocalEmbedder()
    vectors = real.embed_passages(["An essay about education.", "Another sentence."])
    assert vectors.shape == (2, 384) == (2, real.dim)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)
    assert real.embed_query("education").shape == (384,)


def bump_mtime(path):
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))


def test_index_and_descriptors_json_version_mismatch_demands_rebuild(tmp_path):
    chunks = synthetic_chunks()
    vectors = EMBEDDER.embed_passages([c["text"] for c in chunks])
    json_path = tmp_path / "writing_descriptors.json"
    payload = {"sha256": "x", "chunks": [{"text": "one"}], "downloaded_at": "2026-01-01"}
    json_path.write_text(json.dumps(payload), encoding="utf-8")
    db = VectorStore(tmp_path / "index.sqlite3")
    db.replace_all(chunks, vectors, EMBEDDER.name, EMBEDDER.dim,
                   descriptors_sha256=descriptors_content_hash(payload))
    assert db.ensure_compatible(EMBEDDER.name, EMBEDDER.dim)["count"] == 72
    # a new download timestamp with identical content is still the same version
    json_path.write_text(json.dumps({**payload, "downloaded_at": "2027-02-02"}), encoding="utf-8")
    bump_mtime(json_path)
    assert db.ensure_compatible(EMBEDDER.name, EMBEDDER.dim)["count"] == 72
    # The check caches on (mtime_ns, size, hash): change the size AND move the mtime so a
    # coarse filesystem clock cannot make the rewrite look unchanged.
    json_path.write_text(json.dumps({**payload, "chunks": [{"text": "two changed"}]}),
                         encoding="utf-8")
    bump_mtime(json_path)
    with pytest.raises(RuntimeError, match="hai phiên bản"):
        db.ensure_compatible(EMBEDDER.name, EMBEDDER.dim)
    json_path.write_text("not json at all", encoding="utf-8")
    bump_mtime(json_path)
    with pytest.raises(RuntimeError, match="hai phiên bản"):
        db.ensure_compatible(EMBEDDER.name, EMBEDDER.dim)


def test_descriptors_hash_ignores_download_time():
    base = {"chunks": [1], "sha256": "a"}
    assert (descriptors_content_hash({**base, "downloaded_at": "a"})
            == descriptors_content_hash({**base, "downloaded_at": "b"}))
    assert descriptors_content_hash(base) != descriptors_content_hash({**base, "chunks": [2]})

