"""Chấm câu trả lời ôn từ bằng quy tắc xác định (không gọi LLM) để kết quả tái lập được.

Nhãn: correct (đúng) · minor_typo (sai chính tả nhẹ hoặc đúng từ nhưng sai dạng) · wrong (sai).
Kiểu "use": quy tắc ở đây chỉ loại câu thiếu từ, quá ngắn, lặp từ để đủ chữ hoặc chép ví dụ.
Câu qua hết quy tắc chỉ là ứng viên "correct"; việc dùng từ có hợp nghĩa hay không do
`sentence_judge` xét sau, và chỉ được hạ điểm, không được nâng điểm.
"""

from collections import Counter
from dataclasses import dataclass

from agent.srs.validators import find_spans, find_surface, normalize, tokens

QUALITY = {"correct": 5, "minor_typo": 3, "wrong": 1}
MIN_SENTENCE_WORDS = 5
MAX_TARGET_USES = 2  # câu thật hiếm khi cần lặp từ đích quá 2 lần
MIN_DISTINCT_WORDS = 4  # số từ khác nhau tối thiểu của cả câu (tính cả từ đích, kể cả cụm)
MAX_REPEAT_SHARE = 0.5  # một từ chiếm quá nửa số từ của câu thì là lặp để đủ chữ


@dataclass(frozen=True)
class Grade:
    label: str  # correct | minor_typo | wrong
    quality: int  # 0..5 đưa vào SM-2
    feedback: str


def edit_distance(a: str, b: str) -> int:
    """Damerau-Levenshtein (hoán vị hai ký tự kề nhau tính 1 lỗi)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


def typo_budget(target: str) -> int:
    n = len(target.replace(" ", ""))
    return 0 if n < 4 else 1 if n < 8 else 2


def grade_fill(card: dict, answer: str) -> Grade:
    example = card["example"]
    surfaces = [normalize(example[s:e]) for s, e in find_spans(example, card["word"], card["forms"])]
    expected = surfaces[0] if surfaces else normalize(card["word"])
    given = normalize(answer)
    if not given:
        return Grade("wrong", 0, f"Chưa có câu trả lời. Đáp án: «{expected}».")
    if given in surfaces:  # mọi chỗ trống đều là từ đích nên dạng nào trong câu cũng được nhận
        return Grade("correct", 5, "Chính xác!")
    base = normalize(card["word"])
    if given == base:
        return Grade("minor_typo", 3, f"Đúng từ nhưng sai dạng. Trong câu cần «{expected}».")
    distance = min(edit_distance(given, expected), edit_distance(given, base))
    if distance <= typo_budget(expected):
        return Grade("minor_typo", 3, f"Gần đúng, chú ý chính tả: «{expected}».")
    return Grade("wrong", 1, f"Chưa đúng. Đáp án: «{expected}».")


def is_degenerate(card: dict, answer: str, words: list[str]) -> bool:
    spans = find_spans(answer, card["word"], card["forms"])
    if len(spans) > MAX_TARGET_USES:
        return True
    if len(set(words)) < MIN_DISTINCT_WORDS:
        return True
    return max(Counter(words).values()) / len(words) > MAX_REPEAT_SHARE


def grade_use(card: dict, answer: str) -> Grade:
    words = tokens(answer)
    if find_surface(answer, card["word"], card["forms"]) is None:
        near = any(
            edit_distance(w, normalize(card["word"])) <= typo_budget(normalize(card["word"]))
            for w in words
        ) if len(tokens(card["word"])) == 1 else False
        if near:
            return Grade("minor_typo", 3, f"Gần đúng, chú ý chính tả của «{card['word']}».")
        return Grade("wrong", 1, f"Câu chưa dùng từ «{card['word']}».")
    if len(words) < MIN_SENTENCE_WORDS:
        return Grade("wrong", 2, f"Hãy viết câu đầy đủ (ít nhất {MIN_SENTENCE_WORDS} từ).")
    if is_degenerate(card, answer, words):
        return Grade("wrong", 1, "Câu lặp từ hoặc quá nghèo từ, chưa phải một câu có nghĩa. "
                                 "Hãy đặt câu đầy đủ với nhiều từ khác nhau.")
    if normalize(answer) == normalize(card["example"]):
        return Grade("minor_typo", 3, "Bạn chép lại câu ví dụ; lần sau hãy tự đặt câu mới.")
    return Grade("correct", 5, "Bạn đã dùng đúng từ trong một câu đầy đủ.")


def grade(card: dict, kind: str, answer: str) -> Grade:
    if kind == "fill":
        return grade_fill(card, answer)
    if kind == "use":
        return grade_use(card, answer)
    raise ValueError("Loại câu hỏi phải là fill hoặc use.")
