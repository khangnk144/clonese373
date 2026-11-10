"""Chuẩn hoá chuỗi và kiểm tra câu ví dụ có chứa từ đích (hoặc biến thể hình thái hợp lệ)."""

import re
import unicodedata

TOKEN = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
VOWELS = set("aeiou")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    return re.sub(r"\s+", " ", text).strip(" \t\r\n.,;:!?\"()[]{}")


def tokens(text: str) -> list[str]:
    return [t.lower().replace("’", "'") for t in TOKEN.findall(text)]


def word_variants(word: str) -> set[str]:
    """Biến thể hình thái theo quy tắc (số nhiều, -ed, -ing, -er/-est, -ly). Từ bất quy tắc
    được khai báo qua `forms` của thẻ."""
    w = word.lower()
    out = {w, w + "s", w + "es", w + "ed", w + "d", w + "ing", w + "er", w + "ers", w + "est",
           w + "ly"}
    if w.endswith("e"):
        out |= {w[:-1] + "ing", w + "r", w + "rs", w + "st"}
    if w.endswith("y") and len(w) > 2 and w[-2] not in VOWELS:
        out |= {w[:-1] + s for s in ("ies", "ied", "ier", "iest", "ily", "iness")}
    if len(w) >= 3 and w[-1] not in VOWELS | {"w", "x", "y"} and w[-2] in VOWELS \
            and w[-3] not in VOWELS:
        out |= {w + w[-1] + s for s in ("ed", "ing", "er", "est")}
    if w.endswith("ic"):
        out.add(w + "ally")
    return out


def accepted_forms(word: str, forms: list[str] | None = None) -> list[set[str]]:
    """Với từ đơn: một tập; với cụm: một tập cho từng token (mỗi token có thể chia dạng)."""
    parts = tokens(word)
    sets = [word_variants(p) for p in parts]
    for form in forms or []:
        form_parts = tokens(form)
        if len(form_parts) == len(sets):
            for s, p in zip(sets, form_parts, strict=True):
                s.add(p)
    return sets


def find_surface(sentence: str, word: str, forms: list[str] | None = None) -> str | None:
    """Trả về đoạn chữ đúng như trong câu nếu câu chứa từ/cụm đích, ngược lại None."""
    sets = accepted_forms(word, forms)
    if not sets:
        return None
    matches = list(TOKEN.finditer(sentence))
    size = len(sets)
    for start in range(len(matches) - size + 1):
        window = matches[start:start + size]
        if all(m.group().lower().replace("’", "'") in s
               for m, s in zip(window, sets, strict=True)):
            return sentence[window[0].start():window[-1].end()]
    return None


def contains_target(sentence: str, word: str, forms: list[str] | None = None) -> bool:
    return find_surface(sentence, word, forms) is not None
