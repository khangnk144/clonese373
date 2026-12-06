"""The deterministic Writing checks, run ONCE in code and handed to both examiners."""

from pathlib import Path

from agent.panel.injection import detect_panel_injection
from agent.writing.checks import check_plagiarism, check_relevance, count_words, load_corpus
from agent.writing.models import MIN_WORDS


def run_checks(item: dict, essay: str, corpus_path, embedder) -> dict:
    """Same result shape as WritingService._deterministic_checks (UC-02), plus the panel's
    injection signal (which also recognises demands aimed at the moderator)."""
    task_type = item["task_type"]
    words = count_words(essay)
    corpus, available = load_corpus(Path(corpus_path) if corpus_path else None)
    corpus = [d for d in corpus if d["task_type"] == task_type]
    plagiarism = check_plagiarism(essay, corpus)
    plagiarism["corpus_available"] = available
    relevance = check_relevance(item, essay, embedder)
    injected = detect_panel_injection(essay)
    flags = [flag for flag, on in (
        ("under_length", words < MIN_WORDS[task_type]),
        ("off_topic", relevance["off_topic"]),
        ("possible_plagiarism", plagiarism["flagged"]),
        ("injection_detected", injected),
    ) if on]
    return {"word_count": words, "min_words": MIN_WORDS[task_type], "flags": flags,
            "plagiarism": {k: plagiarism[k] for k in ("score", "threshold", "flagged",
                                                       "corpus_available")},
            "relevance": relevance}
