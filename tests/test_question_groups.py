"""Group schema checks (agent/question_groups.py) and the bank validator rules built on them."""

import copy
import json

import pytest

from agent.config import ROOT
from agent.question_groups import flatten, group_problems, instruction_limit

READING = {i["item_id"]: i for i in json.loads((ROOT / "data/bank/reading.json").read_text(encoding="utf8"))}
LISTENING = {i["item_id"]: i for i in json.loads((ROOT / "data/bank/listening.json").read_text(encoding="utf8"))}


def group(item, kind):
    return next(g for g in item["question_groups"] if g["type"] == kind)


def broken(item_id, change, skill="reading"):
    item = copy.deepcopy((READING if skill == "reading" else LISTENING)[item_id])
    change(item)
    return group_problems(item, skill)


def test_every_real_item_has_valid_groups():
    for skill, bank in (("reading", READING), ("listening", LISTENING)):
        for item in bank.values():
            assert group_problems(item, skill) == [], item["item_id"]


@pytest.mark.parametrize("change, fragment", [
    (lambda i: i["question_groups"].pop(), "cover every question"),
    (lambda i: group(i, "matching_headings").update(reuse=True, options=group(i, "matching_headings")["options"][:4]), "more headings"),
    (lambda i: group(i, "matching_headings")["options"].append({"label": "i", "text": "dup"}), "unique"),
    (lambda i: i["questions"][0].update(answer_key="ix"), "option label"),
    (lambda i: i["questions"][1].update(answer_key="iv"), "distinct"),
    (lambda i: group(i, "multiple_choice_multi").update(choose=3), "choose"),
    (lambda i: group(i, "yes_no_not_given").update(type="true_false_not_given"), "not allowed"),
    (lambda i: group(i, "short_answer_questions").update(instruction="Answer. Choose ONE WORD ONLY."), "instruction says 1"),
    (lambda i: i["questions"][-1].update(accepted_answers=["far too many words here"]), "accepted_answers"),
    (lambda i: group(i, "multiple_choice_multi").update(type="hocus_pocus"), "hocus_pocus"),
])
def test_s1_structure_problems_are_reported(change, fragment):
    assert any(fragment in p for p in broken("rd-green-roofs-11", change)), fragment


@pytest.mark.parametrize("change, fragment", [
    (lambda g: g["template"]["lines"].pop(), "placeholders"),
    (lambda g: g.pop("template"), "template needs"),
    (lambda g: g["template"]["lines"].append("{rd-silk-13-q4} twice"), "placeholders"),
])
def test_template_placeholders_must_match_the_questions(change, fragment):
    problems = broken("rd-silk-13", lambda i: change(group(i, "note_completion")))
    assert any(fragment in p for p in problems), problems


def test_summary_box_needs_matching_questions_and_a_table_needs_rectangular_rows():
    box = broken("rd-wayfinding-12", lambda i: i["questions"][7].update(question_type="short_answer"))
    assert any("matching" in p for p in box)
    table = broken("rd-silk-13", lambda i: group(i, "table_completion")["template"]["rows"][0].pop())
    assert any("ragged" in p for p in table)


def test_flatten_numbers_groups_inside_the_item_and_tags_questions():
    item = READING["rd-wayfinding-12"]
    questions, groups = flatten(item)
    assert [(g["first"], g["last"]) for g in groups] == [(0, 3), (4, 6), (7, 9), (10, 12)]
    assert {q["question_group"] for q in questions[:4]} == {groups[0]["group_id"]}
    assert groups[0]["item_id"] == item["item_id"]
    assert flatten(READING["rd-green-roofs-11"])[1][3]["stem"].startswith("Which TWO")


@pytest.mark.parametrize("text, limit", [("Write NO MORE THAN TWO WORDS", 2), ("ONE WORD AND/OR A NUMBER", 1),
                                         ("Choose ONE WORD ONLY", 1), ("THREE WORDS", 3), ("any text", None)])
def test_instruction_limit(text, limit):
    assert instruction_limit(text) == limit
