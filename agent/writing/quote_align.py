"""Map a model-written quote back onto the exact span of the (NFC) essay it came from."""

import unicodedata

_FOLD = str.maketrans({"‘": "'", "’": "'", "‛": "'", "“": '"', "”": '"',
                       "„": '"', "–": "-", "—": "-", "−": "-",
                       "‐": "-", "‑": "-"})


def _fold(char: str) -> str:
    # Case is folded too: models capitalise a quote that starts mid-sentence ("In my first year"
    # for "...example, in my first year"). The stored quote is still the essay's own span.
    return unicodedata.normalize("NFKC", char).translate(_FOLD).casefold()


def align_quote(quote: str, essay: str) -> str | None:
    """The quote as it appears in the essay: exact, or the single span that matches after NFC
    plus NFKC, curly-quote/dash and case folding (the stored quote stays verbatim). The essay is
    already NFC (validate_essay), so offsets refer to it. None if absent or ambiguous, or if
    the match would start or end inside a multi-character expansion ("2 of" inside "½ of")."""
    quote = unicodedata.normalize("NFC", quote)
    if quote in essay:
        return quote
    haystack, origin = [], []
    for index, char in enumerate(essay):
        folded = _fold(char)
        haystack.append(folded)
        origin.extend([index] * len(folded))
    text, needle = "".join(haystack), "".join(_fold(c) for c in quote)
    if not needle.strip():
        return None
    starts, position = [], text.find(needle)
    while position != -1:
        starts.append(position)
        position = text.find(needle, position + 1)
    if len(starts) != 1:
        return None
    first, last = starts[0], starts[0] + len(needle) - 1
    if first > 0 and origin[first - 1] == origin[first]:
        return None
    if last + 1 < len(origin) and origin[last + 1] == origin[last]:
        return None
    return essay[origin[first]:origin[last] + 1]
