"""What the grader sees for a Task 1 process diagram or map: a deterministic text description.

The model cannot see the SVG, so `grader_charts` swaps each process/map entry of `charts[]` for
`{chart_type, title, description}` built only from the stored data. Table/line/bar/pie entries pass
through untouched, so chart items are graded exactly as before.
"""

from agent.writing.diagram_map_text import describe_maps
from agent.writing.diagram_validation import DIAGRAM_TYPES


def _quoted(stage):
    return f'"{stage["label"]}"'


def describe_process(chart):
    stages = chart["stages"]
    by_id = {s["id"]: s for s in stages}
    groups = {g["id"]: g["label"] for g in chart["groups"]}
    edges = [(by_id[e["from"]], by_id[e["to"]]) for e in chart["edges"]]
    shape = "a continuous cycle" if chart["cycle"] else "a sequence"
    lines = [f"Process diagram: {chart['title']}. It shows {len(stages)} stages in {shape}."]
    if groups:
        lines.append("Stage groups: " + "; ".join(groups.values()) + ".")
    lines.append("Stages, in order:")
    for i, stage in enumerate(stages, 1):
        group = f" [{groups[stage['group']]}]" if stage.get("group") else ""
        lines.append(f"{i}. {stage['label']}: {stage['caption']}{group}")
    lines.append("Arrows: " + "; ".join(f"{_quoted(a)} -> {_quoted(b)}" for a, b in edges) + ".")
    for stage in stages:
        out = [b for a, b in edges if a is stage]
        into = [a for a, b in edges if b is stage]
        if len(out) > 1:
            lines.append(f"Branch: after {_quoted(stage)} the process splits into "
                         + " and ".join(_quoted(s) for s in out) + ".")
        if len(into) > 1:
            lines.append("Join: " + " and ".join(_quoted(s) for s in into)
                         + f" both lead into {_quoted(stage)}.")
    if chart["cycle"]:
        lines.append(f"The last stage {_quoted(stages[-1])} leads back to the first stage "
                     f"{_quoted(stages[0])}, so the process repeats continuously with no real start or end.")
    else:
        starts = [s for s in stages if not any(b is s for _, b in edges)]
        ends = [s for s in stages if not any(a is s for a, _ in edges)]
        lines.append("The process starts at " + " and ".join(_quoted(s) for s in starts)
                     + " and finishes at " + " and ".join(_quoted(s) for s in ends) + ".")
    return "\n".join(lines)


def describe_diagrams(item: dict) -> str | None:
    """Description of a process_diagram / map item, or None for chart and table items."""
    kind = DIAGRAM_TYPES.get(item.get("question_type"))
    if kind is None:
        return None
    charts = item["charts"]
    return describe_process(charts[0]) if kind == "process" else describe_maps(charts)


def grader_charts(item: dict) -> list[dict]:
    """`charts` as the grader receives them: diagrams become a text description."""
    description = describe_diagrams(item)
    if description is None:
        return item["charts"]
    return [{"chart_type": DIAGRAM_TYPES[item["question_type"]],
             "title": " / ".join(c["title"] for c in item["charts"]),
             "description": description}]
