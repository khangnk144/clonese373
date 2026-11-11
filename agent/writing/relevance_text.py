"""Text preparation for the relevance check: drop text copied from the task, then chunk.

IELTS ignores copied prompt text, so it must not count as evidence of being on topic:
a learner could otherwise append the prompt or a keyword list to an unrelated essay.
"""

import re

COPY_THRESHOLD = 0.5       # share of a unit's word 4-grams that occur in the task text
KEYWORD_DENSITY = 0.6      # share of tokens that are keyword tokens
SHORT_UNIT_TOKENS = 12     # keyword-dense units shorter than this are padding
MIN_CHUNK_WORDS = 40       # shorter paragraphs are merged into a neighbour
WINDOW_WORDS = 120         # long paragraphs / unbroken essays are cut into windows
_TOKEN = re.compile(r"[a-z0-9]+")
_PARAGRAPH = re.compile(r"\n\s*\n")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def _grams(words: list[str], n: int = 4) -> set[tuple]:
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def _is_list(unit: str, count: int) -> bool:
    """A comma/semicolon list of short items, e.g. 'peer feedback, written work, ...'."""
    separators = unit.count(",") + unit.count(";")
    return separators >= 3 and count / (separators + 1) <= 4


def is_task_copy(unit: str, task_grams: set, keyword_tokens: set) -> bool:
    words = tokens(unit)
    if not words:
        return False
    if len(words) >= 4:
        grams = _grams(words)
        if len(grams & task_grams) / len(grams) >= COPY_THRESHOLD:
            return True
    dense = sum(w in keyword_tokens for w in words) / len(words) >= KEYWORD_DENSITY
    return dense and (len(words) < SHORT_UNIT_TOKENS or _is_list(unit, len(words)))


def strip_task_text(essay: str, task_text: str, keyword_tokens: set) -> list[str]:
    """Paragraphs of the essay with copied-from-task sentences/lines removed."""
    task_grams = _grams(tokens(task_text))
    paragraphs = []
    for paragraph in _PARAGRAPH.split(essay):
        kept = [unit.strip() for line in paragraph.splitlines() for unit in _SENTENCE.split(line)
                if unit.strip() and not is_task_copy(unit, task_grams, keyword_tokens)]
        if kept:
            paragraphs.append(" ".join(kept))
    return paragraphs


def chunk_paragraphs(paragraphs: list[str]) -> list[str]:
    """Merge tiny paragraphs, cut long ones into ~120-word windows (embedders truncate)."""
    merged: list[str] = []
    for paragraph in paragraphs:
        if merged and len(merged[-1].split()) < MIN_CHUNK_WORDS:
            merged[-1] += " " + paragraph
        else:
            merged.append(paragraph)
    if len(merged) > 1 and len(merged[-1].split()) < MIN_CHUNK_WORDS:
        tail = merged.pop()  # pop first: `merged[-2] += merged.pop()` reads merged[-2] too early
        merged[-1] += " " + tail
    chunks = []
    for text in merged:
        words = text.split()
        if len(words) <= WINDOW_WORDS * 1.5:
            chunks.append(text)
            continue
        starts = range(0, len(words), WINDOW_WORDS)
        windows = [" ".join(words[s:s + WINDOW_WORDS]) for s in starts]
        if len(windows) > 1 and len(windows[-1].split()) < MIN_CHUNK_WORDS:
            tail = windows.pop()
            windows[-1] += " " + tail
        chunks.extend(windows)
    return chunks
