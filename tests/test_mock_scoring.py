"""Code scoring of every mock question type (agent/mock_scoring.py)."""

import pytest

from agent.mock_scoring import question_correct, score_section, section_flags


def short(key, limit=2, **extra):
    return {"question_type": "short_answer", "answer_key": key, "word_limit": limit, **extra}


@pytest.mark.parametrize("given, ok", [
    ("Waterproof Membrane", True), ("  waterproof   membrane. ", True),   # case, spaces, full stop
    ("membrane", True),                                                   # accepted alternative
    ("a waterproof membrane", False),                                     # 3 words > limit 2
    ("waterproof", False), ("", False), ("   ", False),
])
def test_short_answer_case_whitespace_limit_and_alternatives(given, ok):
    q = short("waterproof membrane", accepted_answers=["membrane"])
    assert question_correct(q, given) is ok


@pytest.mark.parametrize("key, given", [("12", "twelve"), ("thirty", "30"), ("4", "Four"),
                                        ("twenty-five", "25")])
def test_short_answer_number_words_match_digits(key, given):
    assert question_correct(short(key, 1), given)


def test_short_answer_currency_sign_must_not_conflict():
    assert question_correct(short("$30", 1), "30") and not question_correct(short("$30", 1), "£30")


@pytest.mark.parametrize("qtype, key, options", [
    ("multiple_choice", "B. option b", ["A. option a", "B. option b", "C. c"]),
    ("true_false_not_given", "Not Given", ["True", "False", "Not Given"]),
    ("yes_no_not_given", "No", ["Yes", "No", "Not Given"]),
])
def test_option_text_types_need_the_exact_option(qtype, key, options):
    q = {"question_type": qtype, "answer_key": key, "options": options}
    assert question_correct(q, key)
    assert not question_correct(q, options[0]) and not question_correct(q, "")
    assert not question_correct(q, key.lower() if key != key.lower() else "zzz")


def test_matching_uses_the_option_label_ignoring_case_and_spaces():
    q = {"question_type": "matching", "answer_key": "iv"}
    assert question_correct(q, "IV") and question_correct(q, " iv ")
    assert not question_correct(q, "vi") and not question_correct(q, "")


def multi(keys):
    questions = [{"question_type": "multiple_select", "answer_key": k} for k in keys]
    return questions, [{"type": "multiple_choice_multi", "first": 0, "last": len(keys) - 1}]


@pytest.mark.parametrize("answers, expected", [
    ({"0": "A", "1": "C"}, [True, True]),
    ({"0": "C", "1": "A"}, [True, True]),      # order-free
    ({"0": "c", "1": "a"}, [True, True]),      # case
    ({"0": "A", "1": "A"}, [True, False]),     # the same letter is never counted twice
    ({"0": "A", "1": "B"}, [True, False]),
    ({"0": "D", "1": "E"}, [False, False]),
    ({"0": "A"}, [True, False]),
    ({}, [False, False]),
])
def test_choose_two_scores_each_correct_letter_once_in_any_order(answers, expected):
    questions, groups = multi(["A", "C"])
    assert section_flags(questions, answers, groups) == expected


def test_choose_three_group_and_neighbours_are_scored_independently():
    questions, groups = multi(["B", "D", "E"])
    tail = {"question_type": "matching", "answer_key": "ii"}
    paper = {"reading": [*questions, tail], "groups": {"reading": groups}}
    answers = {"0": "E", "1": "B", "2": "D", "3": "ii"}
    assert score_section(paper, "reading", answers) == (4, 4)
    assert score_section(paper, "reading", {"0": "E", "1": "E", "2": "A", "3": "i"}) == (1, 4)


def test_legacy_paper_without_groups_scores_like_before():
    paper = {"listening": [short("farm", 1), {"question_type": "multiple_choice",
                                              "answer_key": "B. x", "options": ["A. y", "B. x"]}]}
    assert score_section(paper, "listening", {"0": "Farm", "1": "B. x"}) == (2, 2)
    assert score_section(paper, "listening", {"0": "farms"}) == (0, 2)
