"""N-gram containment plagiarism check against a local corpus of sample essays."""

import json
import re
from pathlib import Path

from agent.config import ROOT

CORPUS_PATH = ROOT / "runtime" / "corpus" / "writing_samples.json"
CORPUS_KEYS = {"doc_id", "task_type", "source_url", "license", "text"}
# ASCII-only on the ORIGINAL text so character offsets never drift (lower() can change length).
_TOKEN = re.compile(r"[A-Za-z0-9]+")


def load_corpus(path: Path | None = None) -> tuple[list[dict], bool]:
    """Return (documents, corpus_available). A missing file is an empty corpus, not an error."""
    path = path or CORPUS_PATH
    if not path.exists():
        return [], False
    try:
        docs = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"Không đọc được corpus đạo văn {path.name}: {error}") from error
    valid = isinstance(docs, list) and all(
        isinstance(d, dict) and CORPUS_KEYS <= d.keys() and isinstance(d["text"], str)
        and isinstance(d["doc_id"], str) and d["doc_id"]
        and isinstance(d["task_type"], str) and d["task_type"] in {"task1", "task2"}
        and isinstance(d["source_url"], str)
        and isinstance(d["license"], str) and d["license"].strip()
        for d in docs
    )
    if not valid or len({d["doc_id"] for d in docs}) != len(docs):
        raise ValueError(f"Corpus đạo văn {path.name} sai định dạng.")
    return docs, True


def _tokens(text: str):
    return [(m.group().lower(), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def _ngrams(tokens, n):
    return [tuple(t[0] for t in tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def _merge(spans):
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [{"start_char": s, "end_char": e} for s, e in merged]


def check_plagiarism(essay: str, corpus: list[dict], *, n: int = 5, threshold: float = 0.25):
    """score = max over docs of |essay n-grams in doc| / |essay n-grams| (distinct n-grams).

    Spans are merged character ranges in the ESSAY covered by shared n-grams.
    """
    if n < 1:
        raise ValueError("n phải >= 1.")
    tokens = _tokens(essay)
    grams = _ngrams(tokens, n)
    distinct = set(grams)
    score, matches = 0.0, []
    for doc in corpus:
        if not distinct:
            break
        shared = distinct & set(_ngrams(_tokens(doc["text"]), n))
        containment = len(shared) / len(distinct)
        score = max(score, containment)
        if containment >= threshold:
            spans = _merge(
                (tokens[i][1], tokens[i + n - 1][2])
                for i, gram in enumerate(grams) if gram in shared
            )
            matches.append({"doc_id": doc["doc_id"], "containment": containment, "spans": spans})
    matches.sort(key=lambda m: -m["containment"])
    return {"score": score, "threshold": threshold, "flagged": score >= threshold,
            "matches": matches, "corpus_size": len(corpus)}
