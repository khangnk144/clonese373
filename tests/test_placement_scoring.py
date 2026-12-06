"""Code scoring: short-answer normalisation, choice keys, band table, confidence, ranges."""

import pytest

from agent.placement.scoring import normalise_short_answer, rl_estimate, round_half, score_item


def record(level, correct, considered, raw, stop=None, skipped=0):
    return {"prior_difficulty": level, "correct": correct, "considered": considered,
            "skipped": skipped, "raw_decision": raw,
            "decision": "stop" if stop else raw, "stop_reason": stop}


@pytest.mark.parametrize("given,key", [
    ("Five", "five"), ("5", "five"), ("  five. ", "five"), ("90", "90"), ('"OECD"', "oecd"),
    ("twenty", "20"), ("ｆｉｖｅ", "five"), ("New   York", "new york"),
])
def test_short_answer_equivalences(given, key):
    assert normalise_short_answer(given) == normalise_short_answer(key)


@pytest.mark.parametrize("given,key", [
    ("thirty", "30"), ("Sixty", "60"), ("twenty-five", "25"), ("twenty five", "25"),
    ("ninety-nine", "99"), ("one hundred", "100"), ("one hundred and five", "105"),
    ("two hundred five", "205"), ("nine hundred and ninety-nine", "999"),
    ("three hundred twenty-one", "321"), ("forty minutes", "40 minutes"),
    ("Twenty-Five.", "25"), ("seven hundred and twelve people", "712 people"),
])
def test_number_words_up_to_999_match_digit_keys(given, key):
    assert normalise_short_answer(given) == normalise_short_answer(key)


@pytest.mark.parametrize("text,expected", [
    ("five and six", "5 and 6"), ("one hundred and", "100 and"), ("well-known", "well-known"),
    ("twenty-something", "twenty-something"), ("hundred", "hundred"), ("thirty-", "thirty-"),
    ("one two", "1 2"), ("zero", "0"),
])
def test_number_word_parsing_leaves_other_words_alone(text, expected):
    assert normalise_short_answer(text) == expected


@pytest.mark.parametrize("given,key", [
    ("$30", "30"), ("30", "$30"), ("£1,500", "1500"), ("1,500", "1500"), ("€ 20", "20"),
    ("50,000đ", "50000"), ("50,000 ₫", "50,000"), ("$1,250,000", "1250000"), ("£30", "thirty"),
])
def test_currency_symbols_and_thousands_separators_are_ignored(given, key):
    item = {"question_type": "short_answer", "word_limit": 3, "answer_key": key}
    assert score_item(item, {"text": given}) is True


@pytest.mark.parametrize("given,key", [
    ("$30", "£30"), ("€20", "$20"), ("1,50", "150"), ("1,5000", "15000"), ("1.500", "1500"),
    ("1.5", "15"), ("$300", "30"), ("30đ", "$30"),
])
def test_currency_and_separator_handling_never_accepts_a_different_answer(given, key):
    item = {"question_type": "short_answer", "word_limit": 3, "answer_key": key}
    assert score_item(item, {"text": given}) is False


@pytest.mark.parametrize("given,correct", [
    ("30", True), ("$30", True), (" $ 30 ", True), ("£30", False), ("€30", False),
    ("30đ", False), ("30₫", False), ("¥30", False), ("$35", False),
])
def test_a_price_blank_with_a_dollar_key_rejects_other_currencies(given, correct):
    """A form line "Price for a student: $______" keyed "$30": the bare number and the dollar sign
    pass, any other currency is a wrong answer."""
    item = {"question_type": "short_answer", "word_limit": 3, "answer_key": "$30"}
    assert score_item(item, {"text": given}) is correct


def test_letters_that_look_like_currency_stay_part_of_words():
    assert normalise_short_answer("đi chợ") == "đi chợ"
    assert normalise_short_answer("a$b") == "a$b"


def test_short_answer_word_limit_and_choice_keys():
    short = {"question_type": "short_answer", "word_limit": 1, "answer_key": "five"}
    assert score_item(short, {"text": "5"}) is True
    assert score_item(short, {"text": "five countries"}) is False  # over the word limit
    assert score_item(short, {"text": "six"}) is False
    choice = {"question_type": "multiple_choice", "options": ["A. x", "B. y"], "answer_key": "B. y"}
    assert score_item(choice, {"choice": 1}) is True
    assert score_item(choice, {"choice": 0}) is False


def test_round_half_is_half_up():
    assert [round_half(v) for v in (6.25, 6.75, 6.2, 4.0)] == [6.5, 7.0, 6.0, 4.0]


def test_converged_with_enough_answers_is_high_confidence():
    records = [record("mid", 4, 5, "up"), record("high", 3, 5, "stay"),
               record("high", 3, 5, "stay", "converged")]
    est = rl_estimate("reading", records)
    assert est["band_estimate"] == 6.5 and est["confidence"] == "high"
    assert est["band_range"] == [6.0, 7.0]
    assert "Đúng 10/15" in est["evidence"] and "Trung bình → Khó → Khó" in est["evidence"]


def test_band_averages_usable_clusters_at_the_last_level():
    records = [record("mid", 2, 5, "down"), record("low", 3, 5, "stay"),
               record("low", 4, 5, "up", "skill_quota_reached")]
    est = rl_estimate("listening", records)
    assert est["band_estimate"] == 4.5  # mean(4.0, 4.5) = 4.25 -> 4.5
    assert est["confidence"] == "medium" and est["band_range"] == [4.0, 5.0]


def test_thin_data_is_low_confidence_with_wide_range():
    est = rl_estimate("reading", [record("mid", 3, 3, "up"), record("high", 1, 2, "stay",
                                                                   "insufficient_answers")])
    assert est["band_estimate"] == 6.0 and est["confidence"] == "low"
    assert est["band_range"] == [5.0, 7.0]


def test_no_usable_cluster_or_all_skipped_gives_no_band():
    thin = rl_estimate("reading", [record("mid", 1, 2, "down", "insufficient_answers", 3)])
    assert thin["band_estimate"] is None and thin["band_range"] == [0.0, 9.0]
    assert thin["confidence"] == "low"
    skipped = rl_estimate("reading", [record("mid", 0, 0, "stay", "insufficient_answers", 5)])
    assert skipped["band_estimate"] is None and "bỏ qua phần Reading" in skipped["evidence"]
    assert skipped["band_range"] == [0.0, 9.0] and skipped["confidence"] == "low"


def test_early_submit_caps_confidence_at_low():
    records = [record("mid", 4, 5, "up"), record("high", 4, 5, "up"),
               record("high", 2, 3, "stay", "learner_submitted")]
    assert rl_estimate("reading", records)["confidence"] == "low"
