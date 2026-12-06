"""Off-topic detection: embedding similarity AND keyword coverage must both be low.

Similarity is the mean over essay chunks after copied task text is removed. Thresholds
come from the opt-in real-model sweep in tests/test_writing_relevance_calibration.py
(documented in docs/uc02-writing.md): on-topic paraphrases score >= 0.625 and unrelated, padded and
mostly off-topic essays mostly fall below 0.60. 0.60 is deliberately kept below the lowest
on-topic score: a false off-topic cap hurts the learner more than a miss, and the model's
task_relevance is the second layer. Re-measure on real learner essays.
Same-genre essays for a different prompt are only partly separable (the model's
task_relevance covers the rest).
"""

import re

from agent.writing.embedder import Embedder
from agent.writing.relevance_text import chunk_paragraphs, strip_task_text, tokens

HARD_FLOOR = 0.55
MIN_SIMILARITY = 0.60
MIN_KEYWORD_COVERAGE = 0.8
STEM_LENGTH = 5
_WORD = re.compile(r"[a-z]+")


def _stems(text: str, *, content_only: bool) -> set[str]:
    words = _WORD.findall(text.lower())
    if content_only:
        words = [w for w in words if len(w) >= 4] or words
    return {w[:STEM_LENGTH] for w in words}


def _labels(chart: dict) -> list[str]:
    """Series names: column headers, or row labels when the headers are years/numbers (pie);
    stage labels for a process diagram, feature labels for a map."""
    if chart["chart_type"] == "process":
        return [stage["label"] for stage in chart["stages"]]
    if chart["chart_type"] == "map":
        return list(dict.fromkeys(feature["label"] for feature in chart["features"]))
    columns = chart["columns"][1:]
    if all(re.fullmatch(r"(?:q[1-4])?[\s\d.,%/–-]*", c, re.IGNORECASE) for c in columns):
        return [row[0] for row in chart["rows"]]
    return list(columns)


def reference_text(item: dict) -> str:
    """Prompt plus topic keywords (Task 2) or chart titles and series labels (Task 1)."""
    if item["task_type"] == "task2":
        return item["prompt"] + " " + ", ".join(item["topic_keywords"])
    labels = [c["title"] + ": " + ", ".join(_labels(c)) for c in item["charts"]]
    return item["prompt"] + " " + " ".join(labels)


def keywords(item: dict) -> list[str]:
    if item["task_type"] == "task2":
        return list(item["topic_keywords"])
    return [label for c in item["charts"] for label in _labels(c)]


def keyword_coverage(item: dict, essay: str) -> float:
    """Fraction of keywords whose content stems ALL appear in the essay (generic words alone
    such as "area" or "time" must not count a multi-word keyword as covered)."""
    essay_stems = _stems(essay, content_only=False)
    usable = [stems for kw in keywords(item) if (stems := _stems(kw, content_only=True))]
    if not usable:  # no letter-bearing keyword: this signal cannot rescue an essay
        return 0.0
    return sum(1 for stems in usable if stems <= essay_stems) / len(usable)


def check_relevance(item: dict, essay: str, embedder: Embedder) -> dict:
    """Similarity = mean cosine of the essay's chunks (paragraphs / ~120-word windows) to the
    task text, so a long off-topic body cannot hide behind an on-topic introduction. Text
    copied from the task is removed first (see relevance_text). Off-topic when similarity is
    below HARD_FLOOR (coverage cannot rescue it) or below MIN_SIMILARITY with low coverage."""
    reference = reference_text(item)
    keyword_tokens = {t for kw in keywords(item) for t in tokens(kw)}
    paragraphs = strip_task_text(essay, reference, keyword_tokens)
    chunks = chunk_paragraphs(paragraphs)
    coverage = keyword_coverage(item, " ".join(paragraphs))
    if not chunks:  # nothing left after removing the copied task text
        return {"similarity": 0.0, "keyword_coverage": coverage, "off_topic": True}
    vectors = embedder.embed_passages([*chunks, reference])
    similarity = float((vectors[:-1] @ vectors[-1]).mean())
    off_topic = similarity < HARD_FLOOR or (
        similarity < MIN_SIMILARITY and coverage < MIN_KEYWORD_COVERAGE)
    return {"similarity": similarity, "keyword_coverage": coverage, "off_topic": off_topic}
