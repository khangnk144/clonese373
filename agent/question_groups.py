"""Question-group schema for Reading/Listening bank items (stdlib only; shared by the bank
validator, the mock paper builder and the placement loader). Contract: docs/bank/question-types.md.

An item keeps a flat `questions` list (one entry per numbered answer) and declares
`question_groups`: contiguous slices of that list with an instruction, a layout and shared options."""

import re

BOTH = {"reading", "listening"}
# group type -> (skills, allowed question types, template: "no" | "yes")
GROUP_RULES = {
    "true_false_not_given": ({"reading"}, {"true_false_not_given"}, "no"),
    "yes_no_not_given": ({"reading"}, {"yes_no_not_given"}, "no"),
    "multiple_choice": (BOTH, {"multiple_choice"}, "no"),
    "multiple_choice_multi": (BOTH, {"multiple_select"}, "no"),
    "matching_headings": ({"reading"}, {"matching"}, "no"),
    "matching_information": ({"reading"}, {"matching"}, "no"),
    "matching_features": (BOTH, {"matching"}, "no"),
    "matching_sentence_endings": ({"reading"}, {"matching"}, "no"),
    "matching": ({"listening"}, {"matching"}, "no"),
    "sentence_completion": (BOTH, {"short_answer"}, "no"),
    "short_answer_questions": (BOTH, {"short_answer"}, "no"),
    "summary_completion": (BOTH, {"short_answer", "matching"}, "yes"),
    "note_completion": (BOTH, {"short_answer"}, "yes"),
    "form_completion": ({"listening"}, {"short_answer"}, "yes"),
    "table_completion": (BOTH, {"short_answer"}, "yes"),
    "flow_chart_completion": (BOTH, {"short_answer"}, "yes"),
}
OPTION_TYPES = {"matching_headings", "matching_information", "matching_features",
                "matching_sentence_endings", "matching", "multiple_choice_multi"}
TEMPLATE_KEYS = {"lines", "rows", "steps"}  # rows = table layout (with columns)
BLANK = re.compile(r"_{3,}")
PLACEHOLDER = re.compile(r"\{([A-Za-z0-9_.-]+)\}")
TFNG = ["True", "False", "Not Given"]
YNNG = ["Yes", "No", "Not Given"]
WORDS = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4}
LIMIT_IN_TEXT = re.compile(r"\b(ONE|TWO|THREE|FOUR) WORDS?\b")
GROUP_FIELDS = ("group_id", "type", "instruction", "options", "options_title", "reuse", "choose",
                "template", "stem")


def instruction_limit(text: str) -> int | None:
    """Word limit an instruction announces ("NO MORE THAN TWO WORDS" -> 2), else None."""
    match = LIMIT_IN_TEXT.search(text or "")
    return WORDS[match.group(1)] if match else None


def template_cells(template: dict) -> list[str]:
    if "lines" in template:
        return list(template["lines"])
    if "steps" in template:
        return list(template["steps"])
    return [str(c) for row in template.get("rows", []) for c in row]


def _template_problems(group, ids, out):
    tpl = group.get("template")
    gid = group["group_id"]
    if not isinstance(tpl, dict) or len(TEMPLATE_KEYS & tpl.keys()) != 1:
        out.append(f"{gid}: template needs exactly one of lines | table(columns+rows) | steps")
        return
    if "rows" in tpl or "columns" in tpl:
        cols, rows = tpl.get("columns"), tpl.get("rows")
        if not cols or not rows or any(len(r) != len(cols) for r in rows):
            out.append(f"{gid}: template table columns/rows missing or ragged")
            return
    elif not all(isinstance(x, str) for x in template_cells(tpl)) or not template_cells(tpl):
        out.append(f"{gid}: template lines/steps must be non-empty strings")
        return
    found = [m for cell in template_cells(tpl) for m in PLACEHOLDER.findall(cell)]
    if sorted(found) != sorted(ids):
        out.append(f"{gid}: template placeholders {sorted(found)} must be the group's question ids "
                   f"{sorted(ids)}, each exactly once")


def _option_problems(group, questions, out):
    gid, kind = group["group_id"], group["type"]
    options = group.get("options")
    if kind in OPTION_TYPES or (kind == "summary_completion" and options):
        labels = [o.get("label") for o in options or [] if isinstance(o, dict) and o.get("text")]
        if not options or len(labels) != len(options) or len(set(labels)) != len(labels) \
                or not all(isinstance(x, str) and x.strip() for x in labels):
            out.append(f"{gid}: options must be a list of unique {{label, text}}")
            return
        keys = [q.get("answer_key") for q in questions]
        if any(k not in labels for k in keys):
            out.append(f"{gid}: every answer_key must be an option label")
        if group.get("reuse") is False or kind in ("matching_headings", "multiple_choice_multi"):
            if len(set(keys)) != len(keys):
                out.append(f"{gid}: answer keys must be distinct (reuse is not allowed)")
        if kind == "matching_headings" and len(labels) <= len(keys):
            out.append(f"{gid}: give more headings than paragraphs")
        if kind == "multiple_choice_multi":
            if group.get("choose") != len(questions) or not 2 <= len(questions) <= 3:
                out.append(f"{gid}: choose must equal the number of slots (2 or 3)")
            if len(labels) <= len(questions) or len({q["question_text"] for q in questions}) != 1:
                out.append(f"{gid}: more options than slots, same question_text on every slot")
        if kind == "summary_completion" and any(q.get("question_type") != "matching" for q in questions):
            out.append(f"{gid}: a summary with a box uses matching questions")
    elif options:
        out.append(f"{gid}: options not allowed for {kind}")


def _question_problems(group, questions, out):
    kind = group["type"]
    for q in questions:
        qid, qtype = q.get("question_id"), q.get("question_type")
        if qtype == "short_answer":
            limit = q.get("word_limit")
            if not isinstance(limit, int) or limit < 1:
                out.append(f"{qid}: short_answer needs integer word_limit")
                continue
            announced = instruction_limit(group["instruction"])
            if announced and announced != limit:
                out.append(f"{qid}: word_limit {limit} but the instruction says {announced}")
            for alt in q.get("accepted_answers", []):
                if not isinstance(alt, str) or not alt.strip() or len(alt.split()) > limit:
                    out.append(f"{qid}: accepted_answers entries must be non-empty and within word_limit")
        elif qtype == "true_false_not_given" and q.get("options") != TFNG:
            out.append(f"{qid}: options must be {TFNG}")
        elif qtype == "yes_no_not_given" and q.get("options") != YNNG:
            out.append(f"{qid}: options must be {YNNG}")
        elif qtype == "multiple_choice":
            opts = q.get("options") or []
            if not 3 <= len(opts) <= 4 or len(set(opts)) != len(opts):
                out.append(f"{qid}: multiple_choice needs 3-4 distinct options")
        blanks = len(BLANK.findall(q.get("question_text", "")))
        if qtype == "short_answer" and kind != "short_answer_questions" and blanks != 1:
            out.append(f"{qid}: question_text must be one self-contained sentence with one ______ blank")


def group_problems(item: dict, skill: str) -> list[str]:
    """Structural problems of `question_groups` against `questions` (empty list = valid)."""
    out: list[str] = []
    questions, groups = item.get("questions", []), item.get("question_groups")
    if not isinstance(groups, list) or not groups:
        return ["question_groups missing (every question must belong to a group)"]
    by_id = {q.get("question_id"): q for q in questions}
    flat, seen = [], set()
    for group in groups:
        gid = group.get("group_id")
        if not isinstance(gid, str) or not gid.strip() or gid in seen:
            out.append(f"group_id {gid!r} missing or duplicated")
            continue
        seen.add(gid)
        rule = GROUP_RULES.get(group.get("type"))
        if rule is None or skill not in rule[0]:
            out.append(f"{gid}: type {group.get('type')!r} not allowed in {skill}")
            continue
        if not isinstance(group.get("instruction"), str) or not group["instruction"].strip():
            out.append(f"{gid}: instruction missing")
        ids = group.get("question_ids") or []
        flat += ids
        members = [by_id[i] for i in ids if i in by_id]
        if len(members) != len(ids) or not ids:
            out.append(f"{gid}: question_ids must exist in questions")
            continue
        bad = {q.get("question_type") for q in members} - rule[1]
        if bad:
            out.append(f"{gid}: question types {sorted(bad)} not allowed in {group['type']}")
        _option_problems(group, members, out)
        _question_problems(group, members, out)
        if rule[2] == "yes":
            _template_problems(group, ids, out)
        elif group.get("template"):
            out.append(f"{gid}: template not allowed for {group['type']}")
    if flat != [q.get("question_id") for q in questions]:
        out.append("question_groups must cover every question exactly once, in order")
    return out


def flatten(item: dict) -> tuple[list[dict], list[dict]]:
    """(questions with `question_group`, groups with `first`/`last` flat indexes inclusive)."""
    index = {q["question_id"]: i for i, q in enumerate(item["questions"])}
    owner = {qid: g["group_id"] for g in item["question_groups"] for qid in g["question_ids"]}
    questions = [dict(q, question_group=owner[q["question_id"]]) for q in item["questions"]]
    groups = []
    for g in item["question_groups"]:
        first = dict(g, item_id=item["item_id"], first=index[g["question_ids"][0]],
                     last=index[g["question_ids"][-1]])
        if g["type"] == "multiple_choice_multi":
            first["stem"] = item["questions"][first["first"]]["question_text"]
        groups.append(first)
    return questions, groups
