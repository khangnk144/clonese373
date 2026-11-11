"""Descriptor retrieval with argument validation (the only entry point agents should use)."""

from agent.writing.embedder import Embedder
from agent.writing.vector_store import VectorStore

TEST_PARTS = {"writing_task1", "writing_task2"}
SHARED_CRITERIA = ("coherence_cohesion", "lexical_resource", "grammatical_range_accuracy")
CRITERIA = {
    "writing_task1": ("task_achievement", *SHARED_CRITERIA),
    "writing_task2": ("task_response", *SHARED_CRITERIA),
}
MAX_K = 4
MAX_QUERY_CHARS = 300


def retrieve_descriptors(store: VectorStore, embedder: Embedder, *, test_part, criterion,
                         query, band=None, k=3):
    if test_part not in TEST_PARTS:
        raise ValueError("test_part phải là writing_task1 hoặc writing_task2.")
    if criterion not in CRITERIA[test_part]:
        raise ValueError(f"Tiêu chí {criterion!r} không hợp lệ cho {test_part}.")
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"query phải có 1-{MAX_QUERY_CHARS} ký tự.")
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= MAX_K:
        raise ValueError(f"k phải nằm trong 1-{MAX_K}.")
    if band is not None and (isinstance(band, bool) or not isinstance(band, int)
                             or not 1 <= band <= 9):
        raise ValueError("band phải là số nguyên 1-9.")
    store.ensure_compatible(embedder.name, embedder.dim)
    return store.search(embedder.embed_query(query), test_part=test_part,
                        criterion=criterion, band=band, k=k)


def retrieve_exact_band(store: VectorStore, embedder: Embedder, *, test_part, criterion, band,
                        query):
    """The one chunk of this test_part x criterion x band (metadata filter, no neighbours).

    Used by code, not the model, to ground a band cap in the descriptor at the cap band."""
    if test_part not in TEST_PARTS or criterion not in CRITERIA[test_part]:
        raise ValueError(f"Tiêu chí {criterion!r} không hợp lệ cho {test_part}.")
    store.ensure_compatible(embedder.name, embedder.dim)
    return store.search(embedder.embed_query(query), test_part=test_part, criterion=criterion,
                        band=band, band_window=0, k=1)
