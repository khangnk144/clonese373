"""Code scoring of one mock Reading/Listening section (no LLM). Handles every question type of
docs/bank/question-types.md; `answers` maps the question index (string) to the learner's text."""

import re

from agent.placement.scoring import score_item


def _label(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def question_correct(q: dict, value) -> bool:
    """One question on its own. multiple_select slots are order-free: see section_flags."""
    if not str(value or "").strip():
        return False
    kind = q["question_type"]
    if kind == "short_answer":
        return bool(score_item(q, {"text": value}))
    if kind in ("matching", "multiple_select"):
        return _label(value) == _label(q["answer_key"])
    return value == q["answer_key"]  # option text: multiple_choice, true/false, yes/no


def section_flags(questions: list[dict], answers: dict, groups=()) -> list[bool]:
    """Per-question correctness. In a choose-N group each correct letter earns one mark whatever
    slot it sits in, and the same letter is never counted twice."""
    flags = [question_correct(q, answers.get(str(i))) for i, q in enumerate(questions)]
    for group in groups:
        if group["type"] != "multiple_choice_multi":
            continue
        slots = range(group["first"], group["last"] + 1)
        keys = {_label(questions[i]["answer_key"]) for i in slots}
        seen: set[str] = set()
        for i in slots:
            given = _label(answers.get(str(i)))
            flags[i] = bool(given) and given in keys and given not in seen
            seen.add(given)
    return flags


def score_section(paper: dict, skill: str, answers: dict) -> tuple[int, int]:
    """(correct, total) for a stored paper; old papers have no `groups` and score as before."""
    questions = paper[skill]
    flags = section_flags(questions, answers, paper.get("groups", {}).get(skill, ()))
    return sum(flags), len(questions)
