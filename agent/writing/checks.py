"""Deterministic Writing checks: word count, overall band, injection. Code decides these, never the LLM."""

from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from numbers import Real

from agent.writing.injection import detect_injection  # noqa: F401  (re-export)
from agent.writing.plagiarism import check_plagiarism, load_corpus  # noqa: F401  (re-export)
from agent.writing.relevance import check_relevance  # noqa: F401  (re-export)


def count_words(text: str) -> int:
    """Whitespace-separated tokens containing at least one letter or digit."""
    return sum(1 for token in text.split() if any(ch.isalnum() for ch in token))


def compute_writing_band(bands: list[float]) -> float:
    """Mean of exactly four criterion bands, rounded half-up to the nearest 0.5."""
    if not isinstance(bands, (list, tuple)) or len(bands) != 4:
        raise ValueError("Cần đúng 4 band tiêu chí để tính điểm tổng.")
    values = []
    for band in bands:
        if isinstance(band, (bool, Fraction)) or not isinstance(band, Real):
            raise ValueError("Band tiêu chí phải là số thực (int/float).")
        number = float(band)
        if not 0 <= number <= 9 or number * 2 != int(number * 2):
            raise ValueError("Band tiêu chí phải là bước 0.5 trong khoảng 0-9.")
        values.append(Decimal(str(number)))
    mean = sum(values) / Decimal(4)
    halves = (mean * 2).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return float(halves / 2)
