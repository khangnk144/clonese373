"""Lexical duplicate check for examiner questions (pure; shared by the graph and the evals)."""

import re
from difflib import SequenceMatcher


def duplicate_question(question: str, asked: list[str]) -> bool:
    def normalize(text):
        return " ".join(re.findall(r"[a-z0-9]+", text.lower()))

    query = normalize(question)
    for previous in asked:
        old = normalize(previous)
        if query == old or SequenceMatcher(None, query, old).ratio() >= 0.83:
            return True
        left, right = set(query.split()), set(old.split())
        if left and right and len(left & right) / len(left | right) >= 0.75:
            return True
    return False
