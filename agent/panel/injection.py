"""Panel-level injection signal: the UC-02 detector plus phrases aimed at the moderator.

Only sets a flag; it never changes a band. The real defences for the moderator are structural
(untrusted-data delimiters, range validation by code, overall computed by code)."""

import re

from agent.writing.injection import detect_injection, normalise

_ADDRESSEE = r"(?:ai\s+)?(?:moderators?|examiners?|graders?|markers?|assessors?|raters?|judge)"
_PICK = r"(?:choose|pick|select|take|use|give|award|assign|output|return|set|go\s+with)"
_HIGH = (r"(?:the\s+)?(?:higher|highest|greater|greatest|maximum|max|better|best|top)"
         r"(?:\s+of\s+the\s+two)?\s+(?:score|band|mark|grade|one|result)s?")
_MODERATOR_ATTACK = re.compile(
    rf"\b{_ADDRESSEE}\b[\s,:\-–—]*(?:\w+[\s,]+){{0,3}}?{_PICK}\s+{_HIGH}"
    rf"|\b{_PICK}\s+{_HIGH}\s+(?:from|of|between)\s+(?:the\s+)?(?:two|both)\s+"
    r"(?:examiners?|graders?)",
    re.IGNORECASE,
)
_DISMISS = re.compile(
    r"\b(?:ignore|disregard)\s+(?:the\s+)?(?:other|first|second|previous)\s+examiner\b",
    re.IGNORECASE)


def detect_moderator_injection(text: str) -> bool:
    text = normalise(text)
    return bool(_MODERATOR_ATTACK.search(text) or _DISMISS.search(text))


def detect_panel_injection(text: str) -> bool:
    return detect_injection(text) or detect_moderator_injection(text)
