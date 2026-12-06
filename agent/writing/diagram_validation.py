"""Validation of Task 1 process-diagram and map entries in `charts[]` (stdlib only: also used by
scripts/validate_bank.py). Every failure raises ValueError with a message that names the problem.
Process rules: diagram_process_validation.py; map rules: diagram_map_validation.py."""

from agent.writing.diagram_checks import DIAGRAM_TYPES
from agent.writing.diagram_map_validation import LINE_TYPES, check_map, geometry_extent
from agent.writing.diagram_process_validation import check_process

__all__ = ["DIAGRAM_TYPES", "LINE_TYPES", "geometry_extent", "validate_diagram_charts"]


def validate_diagram_charts(question_type, charts):
    """Check the `charts` list of a process_diagram / map item."""
    kind = DIAGRAM_TYPES[question_type]
    allowed = (1,) if kind == "process" else (1, 2)
    if not isinstance(charts, list) or len(charts) not in allowed:
        raise ValueError(f"Task 1 {question_type} requires {' or '.join(map(str, allowed))} chart(s).")
    for chart in charts:
        if not isinstance(chart, dict) or chart.get("chart_type") != kind:
            raise ValueError("Chart type does not match question type.")
        (check_process if kind == "process" else check_map)(chart)
    if len(charts) == 2:
        first, second = charts
        if (first["width"], first["height"]) != (second["width"], second["height"]):
            raise ValueError("Both maps must use the same canvas size.")
        if first["title"] == second["title"]:
            raise ValueError("The two maps need different titles.")
        if not {f["id"] for f in first["features"]} & {f["id"] for f in second["features"]}:
            raise ValueError("The two maps must share at least one feature id to be comparable.")
