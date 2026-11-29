"""UC-06 intake: vocabulary the learner can add as cards, taken from a finished UC-02/UC-03 run.

Pure code. The returned text belongs in the HTTP response only; it must never reach a trace.
UC-02: corrections with category "lexis" (original, suggestion, reason). UC-03: the quotes the
assessor cited as Lexical Resource evidence; the learner chooses and confirms the word."""

import re

MAX_WORD_CHARS = 60  # AddCardBody.word
MAX_CONTEXT_CHARS = 600  # AddCardBody.context
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")


def sentence_containing(text: str, fragment: str) -> str | None:
    """The sentence of `text` that holds `fragment` (clipped to the card context limit)."""
    start = text.find(fragment) if fragment else -1
    if start < 0:
        return None
    begin = 0
    for boundary in _SENTENCE_END.finditer(text):
        if boundary.end() <= start:
            begin = boundary.end()
        elif boundary.start() >= start:
            return text[begin:boundary.start()].strip()[:MAX_CONTEXT_CHARS]
    return text[begin:].strip()[:MAX_CONTEXT_CHARS]


def writing_lexis_candidates(corrections, essay: str) -> list[dict]:
    """UC-02 lexis corrections. `word` is the suggested form when it fits a card, else None."""
    out = []
    for correction in corrections or []:
        if correction.get("category") != "lexis":
            continue
        suggestion = correction["suggestion"].strip()
        out.append({
            "original": correction["original"], "suggestion": suggestion,
            "reason": correction["reason"],
            "word": suggestion if len(suggestion) <= MAX_WORD_CHARS else None,
            "context": sentence_containing(essay, correction["original"]),
            "source": "writing_lexis",
        })
    return out


def speaking_lexis_candidates(assessment: dict | None, answers) -> list[dict]:
    """UC-03 Lexical Resource evidence quotes (learner's own words) as suggestions only."""
    if not assessment:
        return []
    out, seen = [], set()
    for criterion in assessment.get("criteria", []):
        if criterion.get("criterion") != "lexical_resource":
            continue
        for evidence in criterion.get("evidence", []):
            quote = evidence["quote"].strip()
            if quote in seen:
                continue
            seen.add(quote)
            turn = next((a for a in answers if a.turn_id == evidence.get("turn_id")), None)
            out.append({
                "quote": quote, "turn_id": evidence.get("turn_id"),
                "word": quote if len(quote) <= MAX_WORD_CHARS else None,
                "context": sentence_containing(turn.text, quote) if turn else None,
                "source": "speaking_lexis",
            })
    return out
