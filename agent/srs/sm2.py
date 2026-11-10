"""SM-2 (P. Wozniak, SuperMemo 2, 1990). Chạy trong tool; LLM không bao giờ tự tính lịch ôn.

Quy ước cài đặt (ghi rõ để đối chiếu với bản tham chiếu):
- quality (grade) là số nguyên 0..5.
- quality < 3: làm lại từ đầu (repetitions = 0, interval = 1 ngày), E-Factor GIỮ NGUYÊN.
- quality >= 3: lần 1 → 1 ngày, lần 2 → 6 ngày, từ lần 3: round(interval * EF) với EF TRƯỚC khi cập nhật.
  "round" là làm tròn nửa lên (floor(x + 0.5)).
- E-Factor mới = EF + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), tối thiểu 1.3, làm tròn 2 chữ số.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

MIN_EF = Fraction(13, 10)
INITIAL_EF = 2.5
MAX_QUALITY = 5


@dataclass(frozen=True)
class CardState:
    ease: float = INITIAL_EF
    interval: int = 0  # ngày
    repetitions: int = 0


def next_state(state: CardState, quality: int) -> CardState:
    if isinstance(quality, bool) or not isinstance(quality, int) or not 0 <= quality <= MAX_QUALITY:
        raise ValueError("quality phải là số nguyên từ 0 đến 5.")
    if quality < 3:
        return CardState(state.ease, 1, 0)
    ease = Fraction(str(state.ease))  # số học chính xác, tránh lỗi làm tròn nhị phân
    if state.repetitions == 0:
        interval = 1
    elif state.repetitions == 1:
        interval = 6
    else:
        interval = math.floor(state.interval * ease + Fraction(1, 2))
    penalty = 5 - quality
    new_ease = ease + Fraction(1, 10) - penalty * (Fraction(8, 100) + penalty * Fraction(2, 100))
    new_ease = max(MIN_EF, new_ease)
    return CardState(round(float(new_ease), 2), interval, state.repetitions + 1)


def due_date(reviewed_on: date, state: CardState) -> date:
    return reviewed_on + timedelta(days=state.interval)
