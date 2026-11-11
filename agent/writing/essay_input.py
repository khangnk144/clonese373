"""Validation of the essay at the system boundary: before any trace, save or model call."""

import re
import unicodedata

from agent.writing.checks import count_words
from agent.writing.injection import normalise
from agent.writing.models import MAX_ESSAY_CHARS

# The reserved delimiters, in any case, spacing or zero-width variant (normalise strips Cf chars).
_MARKER = re.compile(r"<<<\s*candidate_essay_(?:start|end)\s*>>>", re.IGNORECASE)


def validate_essay(essay) -> str:
    """Return the stripped, NFC-normalised essay or raise a Vietnamese ValueError.

    The stored essay is the NFC form, so every evidence offset refers to it."""
    if not isinstance(essay, str):
        raise ValueError("Bài viết phải là văn bản.")
    essay = unicodedata.normalize("NFC", essay).strip()
    if not essay or len(essay) > MAX_ESSAY_CHARS:
        raise ValueError(f"Nhập bài viết từ 1 đến {MAX_ESSAY_CHARS} ký tự.")
    try:
        essay.encode("utf-8")  # lone surrogates cannot be stored or sent
    except UnicodeEncodeError:
        raise ValueError("Bài viết chứa ký tự không hợp lệ (không mã hóa được UTF-8).") from None
    if _MARKER.search(normalise(essay)):
        raise ValueError("Bài làm chứa chuỗi điều khiển dành riêng cho hệ thống; hãy xóa chuỗi đó.")
    if count_words(essay) < 1:
        raise ValueError("Bài viết cần có ít nhất một từ.")
    return essay
