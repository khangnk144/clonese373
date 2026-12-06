"""Code scoring for Reading/Listening: item answers, cluster bands, skill estimate. No LLM."""

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal

from agent.placement.number_words import words_to_digits
from agent.writing.checks import count_words

# Heuristic practice table (level x raw decision), not an official IELTS conversion.
BAND_TABLE = {
    "low": {"down": 3.5, "stay": 4.0, "up": 4.5},
    "mid": {"down": 5.0, "stay": 5.5, "up": 6.0},
    "high": {"down": 6.0, "stay": 6.5, "up": 7.5},
}
USABLE_MIN = 3  # a cluster with fewer answered items says nothing about the level
HIGH_CONFIDENCE_ANSWERS = 8
# A currency sign right before a number, the dong sign/letter right after one, and comma
# thousands groups ("1,500"; "1,50" and "1,5000" are not thousands groups and stay as they are).
CURRENCY_BEFORE = re.compile(r"([$£€¥])\s*(?=\d)")
CURRENCY_AFTER = re.compile(r"(?<=\d)\s*[₫đ](?!\w)")
THOUSANDS = re.compile(r"\b\d{1,3}(?:,\d{3})+\b")
LEVEL_LABEL = {"low": "Dễ", "mid": "Trung bình", "high": "Khó"}
STOP_LABEL = {
    "converged": "kết quả ổn định ở cùng mức",
    "skill_quota_reached": "đã làm đủ 3 cụm của kỹ năng này",
    "total_cap_reached": "đạt giới hạn 30 câu Reading/Listening",
    "level_exhausted": "ngân hàng đề hết câu ở mức tiếp theo",
    "insufficient_answers": "quá ít câu được trả lời trong cụm",
    "learner_submitted": "người học nộp phần sớm",
}
SKILL_LABEL = {"reading": "Reading", "listening": "Listening", "writing": "Writing",
               "speaking": "Speaking"}


def round_half(value: float) -> float:
    """Half-up to the nearest 0.5 (6.25 -> 6.5, 6.75 -> 7.0)."""
    halves = (Decimal(str(value)) * 2).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return float(halves / 2)


# A skill without an estimate carries the whole IELTS scale as its range: "we know nothing", never
# a made-up narrow interval. band_estimate stays null and confidence stays low.
NO_ESTIMATE_RANGE = [0.0, 9.0]


def band_range(band: float | None, confidence: str) -> list[float]:
    if band is None:
        return list(NO_ESTIMATE_RANGE)
    width = 1.0 if confidence == "low" else 0.5
    return [max(0.0, band - width), min(9.0, band + width)]


def _prepared(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold().strip()


def _currencies(text: str) -> set[str]:
    """Currency signs attached to a number ("đ" and "₫" are the same currency)."""
    signs = {m.group(1) for m in CURRENCY_BEFORE.finditer(text)}
    return signs | {"₫" for _ in CURRENCY_AFTER.finditer(text)}


def normalise_short_answer(text: str) -> str:
    text = CURRENCY_AFTER.sub("", CURRENCY_BEFORE.sub("", _prepared(text)))
    text = THOUSANDS.sub(lambda m: m.group().replace(",", ""), text)
    text = re.sub(r"\s+", " ", text).strip(" .,;:!?\"'")
    return " ".join(words_to_digits(text.split()))


def _matches_key(text: str, key: str) -> bool:
    given, wanted = _currencies(_prepared(text)), _currencies(_prepared(key))
    if given and wanted and given != wanted:  # "$30" is not "£30"; a missing sign is fine
        return False
    return normalise_short_answer(text) == normalise_short_answer(key)


def score_item(item: dict, response: dict) -> bool:
    """`response` holds `choice` (0-based option index) or `text`; skips are never scored."""
    if item["question_type"] == "short_answer":
        text = response["text"]
        if item.get("word_limit") and count_words(text) > item["word_limit"]:
            return False
        return any(_matches_key(text, key)
                   for key in (item["answer_key"], *item.get("accepted_answers", [])))
    return item["options"][response["choice"]] == item["answer_key"]


def rl_estimate(skill: str, records: list[dict]) -> dict:
    """SkillPlacement fields for one objective skill from its cluster records."""
    answered = sum(r["considered"] for r in records)
    if not answered:
        return {"skill": skill, "band_estimate": None, "band_range": list(NO_ESTIMATE_RANGE),
                "confidence": "low",
                "evidence": f"Người học bỏ qua phần {SKILL_LABEL[skill]}; "
                            "chưa đủ dữ liệu ước lượng."}
    usable = [r for r in records if r["considered"] >= USABLE_MIN]
    band = None
    if usable:
        level = usable[-1]["prior_difficulty"]
        bands = [BAND_TABLE[level][r["raw_decision"]] for r in usable
                 if r["prior_difficulty"] == level]
        band = round_half(sum(bands) / len(bands))
    stop = records[-1]["stop_reason"]
    usable_answered = sum(r["considered"] for r in usable)
    if band is None or stop in ("insufficient_answers", "learner_submitted") \
            or usable_answered < HIGH_CONFIDENCE_ANSWERS:
        confidence = "low"
    elif stop == "converged":
        confidence = "high"
    else:
        confidence = "medium"
    correct = sum(r["correct"] for r in records)
    skipped = sum(r["skipped"] for r in records)
    path = " → ".join(LEVEL_LABEL[r["prior_difficulty"]] for r in records)
    evidence = (f"Đúng {correct}/{answered} câu đã trả lời (bỏ qua {skipped}) qua "
                f"{len(records)} cụm: {path}. Dừng: {STOP_LABEL.get(stop, 'kết thúc phần')}.")
    if band is None:
        evidence += " Chưa đủ câu trả lời trong một cụm để ước lượng."
    return {"skill": skill, "band_estimate": band,
            "band_range": band_range(band, confidence),
            "confidence": confidence, "evidence": evidence}
