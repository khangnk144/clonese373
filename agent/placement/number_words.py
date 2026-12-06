"""English number words 0-999 -> digits, for short-answer matching ("thirty" == "30").

Covers "twenty-five" / "twenty five", "one hundred", "one hundred and five", "two hundred five".
Words that are not part of a number are left untouched; "and" is consumed only right after
"hundred" when a number follows it."""

UNITS = {w: n for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
NUMBER_WORDS = set(UNITS) | set(TENS) | {"hundred"}


def _split_hyphens(tokens: list[str]) -> list[str]:
    out = []
    for token in tokens:
        parts = token.split("-")
        out.extend(parts if len(parts) > 1 and all(p in NUMBER_WORDS for p in parts) else [token])
    return out


def _below_hundred(tokens: list[str], i: int) -> tuple[int | None, int]:
    """(value, tokens used) for 0-99 starting at i, or (None, 0)."""
    word = tokens[i] if i < len(tokens) else None
    if word in TENS:
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if nxt in UNITS and 1 <= UNITS[nxt] <= 9:
            return TENS[word] + UNITS[nxt], 2
        return TENS[word], 1
    if word in UNITS:
        return UNITS[word], 1
    return None, 0


def _number(tokens: list[str], i: int) -> tuple[int | None, int]:
    value, used = _below_hundred(tokens, i)
    if used == 1 and 1 <= value <= 9 and i + 1 < len(tokens) and tokens[i + 1] == "hundred":
        start = i + 2
        if start < len(tokens) and tokens[start] == "and":
            start += 1
        rest, more = _below_hundred(tokens, start)
        if more and rest:
            return value * 100 + rest, start + more - i
        return value * 100, 2
    return value, used


def words_to_digits(tokens: list[str]) -> list[str]:
    tokens, out, i = _split_hyphens(tokens), [], 0
    while i < len(tokens):
        value, used = _number(tokens, i)
        if used:
            out.append(str(value))
            i += used
        else:
            out.append(tokens[i])
            i += 1
    return out
