"""UC-02 plagiarism eval, committed corpus and corpus builder (pure: no model, no network)."""

import json
import random

import pytest

from agent.writing.corpus_build import (
    CorpusBuildError,
    build_corpus,
    load_self_written,
    normalise_text,
    source_problem,
    write_corpus,
)
from agent.writing.plagiarism import check_plagiarism, load_corpus
from evals.writing_plagiarism_metrics import (
    MAX_FPR,
    MIN_RECALL,
    SELF_WRITTEN,
    SYNONYMS,
    evaluate,
    independent_essays,
    make_variants,
    plagiarism_precision_recall,
    random_replace,
)


@pytest.fixture(scope="module")
def corpus():
    return load_self_written(SELF_WRITTEN)


def test_committed_corpus_shape(corpus):
    assert len(corpus) >= 12
    assert {d["task_type"] for d in corpus} == {"task1", "task2"}
    assert len({d["doc_id"] for d in corpus}) == len(corpus)
    for doc in corpus:
        assert doc["license"] == "CC-BY-4.0"
        assert doc["author"] == "nhom-38 — LLM-assisted draft"
        assert doc["kind"] == "model_answer_for_plagiarism_corpus"
        assert not {"band", "overall_band", "ground_truth", "label"} & doc.keys()
        assert len(doc["text"].split()) >= (150 if doc["task_type"] == "task1" else 240)


def test_committed_corpus_loads_with_production_loader(corpus, tmp_path):
    path = tmp_path / "writing_samples.json"
    write_corpus(corpus, path)
    docs, available = load_corpus(path)
    assert available and len(docs) == len(corpus)


def test_variants_are_deterministic_and_change_the_text(corpus):
    first = make_variants(corpus[0]["text"], 7)
    assert first == make_variants(corpus[0]["text"], 7)
    assert set(first) == {"word_swaps", "reordered", "paraphrase_rules", "partial_copy",
                          "heavy_stress"}
    assert all(text != corpus[0]["text"] for text in first.values())
    assert all(isinstance(word, str) for word in SYNONYMS.values())


def test_eval_meets_assignment_targets(corpus):
    metrics = evaluate(corpus)
    assert metrics["near_copies"] >= 20 and metrics["independent_essays"] >= 20
    assert metrics["recall"] >= MIN_RECALL
    assert metrics["false_positive_rate"] <= MAX_FPR
    assert metrics["precision"] is not None and metrics["precision"] >= 0.9
    assert plagiarism_precision_recall() == metrics  # same numbers through the eval case


def test_independent_essays_are_not_in_the_corpus(corpus):
    texts = {d["text"] for d in corpus}
    assert all(text not in texts for _, _, text in independent_essays())
    for _, task, text in independent_essays():
        docs = [d for d in corpus if d["task_type"] == task]
        assert check_plagiarism(text, docs)["score"] < 0.25


def test_heavy_word_replacement_is_missed_and_reported(corpus):
    """The tool is an n-gram check: replacing ~30% of the words defeats it. Documented limit."""
    metrics = evaluate(corpus)
    assert metrics["sensitivity"]["word_replacement_0.3"] < MIN_RECALL
    assert metrics["sensitivity"]["word_replacement_0.1"] >= MIN_RECALL
    assert random_replace("one two three", random.Random(1), 0.0) == "one two three"


# ---- corpus builder ----------------------------------------------------------------------
def manifest(tmp_path, sources, allowed=("CC-BY-4.0",)):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({
        "self_written": str(SELF_WRITTEN), "allowed_licenses": list(allowed),
        "sources": sources}), encoding="utf-8")
    return path


def source(**kw):
    return {"doc_id": "pub-1", "task_type": "task2", "url": "https://real.example.net/a",
            "license": "CC-BY-4.0", "attribution": "Someone", **kw}


ESSAY = "word " * 80


def test_builder_always_includes_self_written_and_skips_downloads_offline(tmp_path):
    docs, report = build_corpus(manifest(tmp_path, [source()]), fetch=None)
    assert report["self_written"] == 14 and report["downloaded"] == 0
    assert len(docs) == 14 and report["skipped"][0]["doc_id"] == "pub-1"


def test_builder_adds_valid_sources_and_rejects_the_rest(tmp_path):
    sources = [
        source(),
        source(doc_id="pub-2", license="All rights reserved"),
        source(doc_id="pub-3", url="https://example.org/PLACEHOLDER"),
        source(doc_id="pub-4", task_type="task3"),
        source(doc_id="pub-5", url="https://real.example.net/short"),
        source(doc_id="pub-6", url="https://real.example.net/boom"),
        source(doc_id="self-t1-hue-exercise-classes"),  # duplicate id
    ]

    def fetch(url):
        if url.endswith("short"):
            return "too short"
        if url.endswith("boom"):
            raise OSError("network")
        return ESSAY

    docs, report = build_corpus(manifest(tmp_path, sources), fetch=fetch)
    assert report["downloaded"] == 1 and len(docs) == 15
    added = docs[-1]
    assert (added["doc_id"], added["license"], added["source_url"]) == (
        "pub-1", "CC-BY-4.0", "https://real.example.net/a")
    reasons = {s["doc_id"]: s["reason"] for s in report["skipped"]}
    assert set(reasons) == {"pub-2", "pub-3", "pub-4", "pub-5", "pub-6",
                            "self-t1-hue-exercise-classes"}
    assert "giấy phép" in reasons["pub-2"] and "URL" in reasons["pub-3"]
    assert "boom" not in json.dumps(reasons) and "OSError" in reasons["pub-6"]


def test_real_manifest_has_no_invented_sources():
    from agent.writing.corpus_build import MANIFEST
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["sources"] == []
    assert source_problem(data["_template_do_not_use"], set(data["allowed_licenses"]))


def test_write_corpus_rejects_a_bad_file(tmp_path):
    out = tmp_path / "bad.json"
    with pytest.raises(ValueError):
        write_corpus([{"doc_id": "x", "task_type": "task2", "source_url": "u",
                       "license": "", "text": "t"}], out)
    assert not out.exists()
    with pytest.raises(CorpusBuildError):
        build_corpus(tmp_path / "missing.json")


def test_normalise_text():
    assert normalise_text("  a  b\r\n\r\n\r\n\r\nc​ ") == "a b\n\nc"
