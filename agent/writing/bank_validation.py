"""Schema and provenance validation for the Writing question bank."""

from numbers import Real

from agent.writing.diagram_validation import DIAGRAM_TYPES, validate_diagram_charts

LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0"}
COMMON_KEYS = {
    "item_id", "skill", "task_type", "question_type", "topic", "target_band", "source",
    "license", "author", "created_at", "time_minutes", "min_words", "prompt",
    "reference_ids", "verification",
}
TASK1_KEYS = COMMON_KEYS | {"charts", "data_note", "key_features"}
TASK2_KEYS = COMMON_KEYS | {"required_parts", "topic_keywords"}
CHART_FOR_QUESTION = {"line_graph": "line", "bar_chart": "bar", "pie_chart": "pie", "table": "table"}
TASK1_TYPES = set(CHART_FOR_QUESTION) | {"mixed_charts"} | set(DIAGRAM_TYPES)
# `changes` is the grading reference for maps (what differs between the maps); never shown to learners.
MAP_KEYS = TASK1_KEYS | {"changes"}
TASK2_TYPES = {
    "opinion", "discussion", "problem_solution", "advantages_disadvantages",
    "two_part_question",
}
TASK_LIMITS = {"task1": (20, 150), "task2": (40, 250)}
CHART_KEYS = {"chart_type", "title", "unit", "columns", "rows"}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _text_list(value, minimum=1, maximum=None):
    return (isinstance(value, list) and len(value) >= minimum
            and (maximum is None or len(value) <= maximum) and all(_text(v) for v in value))


def _number(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def _check_provenance(item, allow_drafts):
    verification = item["verification"]
    if not isinstance(verification, dict):
        raise ValueError("Invalid bank verification metadata.")
    if not isinstance(item["license"], str) or item["license"] not in LICENSES:
        raise ValueError("Unsupported question bank license.")
    source = item["source"]
    if not isinstance(source, str):
        raise ValueError("Unknown bank provenance.")
    if source == "llm_generated":
        if verification.get("status") != "pending_human_review":
            raise ValueError("LLM drafts must honestly retain pending_human_review.")
        if verification.get("reviewer") or verification.get("reviewed_at"):
            raise ValueError("A pending draft must not claim completed human review.")
        if not allow_drafts:
            raise ValueError("Draft bank disabled. This item still needs human review.")
    elif source == "llm_generated_verified":
        if verification.get("status") != "approved" or not all(
            verification.get(k) for k in ["reviewer", "reviewed_at"]
        ):
            raise ValueError("Verified LLM items require recorded human approval.")
    elif source not in {"self_written", "open_license"}:
        raise ValueError("Unknown bank provenance.")


def _check_chart(chart):
    if not isinstance(chart, dict) or chart.keys() != CHART_KEYS:
        raise ValueError("Invalid chart structure.")
    if (not isinstance(chart["chart_type"], str)
            or chart["chart_type"] not in set(CHART_FOR_QUESTION.values())):
        raise ValueError("Unknown chart type.")
    if not _text(chart["title"]) or not _text(chart["unit"]):
        raise ValueError("A chart requires a title and unit.")
    columns, rows = chart["columns"], chart["rows"]
    if not _text_list(columns, 2) or not isinstance(rows, list) or not rows:
        raise ValueError("A chart requires columns and rows.")
    for row in rows:
        if not isinstance(row, list) or len(row) != len(columns) or not _text(row[0]):
            raise ValueError("Chart rows must be rectangular with a text label first.")
        if not all(_number(cell) for cell in row[1:]):
            raise ValueError("Chart data cells must be numeric.")
    if chart["chart_type"] == "pie":
        for index in range(1, len(columns)):
            if abs(sum(row[index] for row in rows) - 100) > 0.01:
                raise ValueError("Pie chart columns must sum to 100.")


def _check_task1(item):
    charts = item["charts"]
    if not isinstance(charts, list):
        raise ValueError("Task 1 requires a charts list.")
    qtype = item["question_type"]
    if qtype in DIAGRAM_TYPES:
        validate_diagram_charts(qtype, charts)
        if qtype == "map" and not _text_list(item["changes"], 1):
            raise ValueError("A map item requires a non-empty changes list.")
        if not _text(item["data_note"]) or not _text_list(item["key_features"], 1):
            raise ValueError("Task 1 requires data_note and key_features.")
        return
    expected = 2 if qtype == "mixed_charts" else 1
    if len(charts) != expected:
        raise ValueError(f"Task 1 {qtype} requires {expected} chart(s).")
    for chart in charts:
        _check_chart(chart)
    kinds = [c["chart_type"] for c in charts]
    if qtype == "mixed_charts":
        if len(set(kinds)) != 2:
            raise ValueError("Mixed charts need two different chart types.")
    elif kinds != [CHART_FOR_QUESTION[qtype]]:
        raise ValueError("Chart type does not match question type.")
    if not _text(item["data_note"]) or not _text_list(item["key_features"], 1):
        raise ValueError("Task 1 requires data_note and key_features.")


def _check_task2(item):
    if not _text_list(item["required_parts"], 1):
        raise ValueError("Task 2 requires required_parts.")
    if not _text_list(item["topic_keywords"], 6, 10):
        raise ValueError("Task 2 requires 6-10 topic_keywords.")


def validate_writing_bank(items, *, allow_drafts):
    if not isinstance(items, list) or not items:
        raise ValueError("Writing bank must be a non-empty array.")
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid writing bank item.")
        task = item.get("task_type")
        if not isinstance(task, str) or task not in TASK_LIMITS:
            raise ValueError("Unknown Writing task_type.")
        keys = TASK2_KEYS if task == "task2" else MAP_KEYS if item.get("question_type") == "map" else TASK1_KEYS
        if item.keys() != keys:
            raise ValueError("Invalid writing bank metadata keys.")
        for key in ["item_id", "topic", "author", "created_at", "prompt"]:
            if not _text(item[key]):
                raise ValueError(f"Missing bank metadata: {key}.")
        if item["item_id"] in seen:
            raise ValueError("Duplicate bank item ID.")
        seen.add(item["item_id"])
        if item["skill"] != "writing":
            raise ValueError("Expected a Writing item.")
        valid_types = TASK1_TYPES if task == "task1" else TASK2_TYPES
        if not isinstance(item["question_type"], str) or item["question_type"] not in valid_types:
            raise ValueError("Unknown Writing question_type.")
        if (item["time_minutes"], item["min_words"]) != TASK_LIMITS[task]:
            raise ValueError("Unexpected time_minutes/min_words for this task.")
        bands = item["target_band"]
        if (not isinstance(bands, list) or len(bands) != 2 or not all(_number(b) for b in bands)
                or not 4 <= bands[0] <= bands[1] <= 8
                or any(b * 2 != int(b * 2) for b in bands)):
            raise ValueError("Invalid target band practice range.")
        if not _text_list(item["reference_ids"], 1):
            raise ValueError("Missing reference_ids.")
        _check_provenance(item, allow_drafts)
        (_check_task1 if task == "task1" else _check_task2)(item)
    return items
