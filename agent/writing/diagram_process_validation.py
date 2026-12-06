"""Process-diagram checks: {chart_type, title, cycle, stages[{id,label,caption,group?,col?,row?}],
edges[{from,to}], groups[{id,label}]}. `stages` is the process order; every edge must point forward in
that order, except the closing edge of a cycle (last -> first)."""

from agent.writing.diagram_checks import ident, keys, text

PROCESS_KEYS = {"chart_type", "title", "cycle", "stages", "edges", "groups"}
STAGE_REQUIRED = {"id", "label", "caption"}
STAGE_OPTIONAL = {"group", "col", "row"}
MAX_GRID = 5  # col/row index bound for flow layouts


def _has_cycle(ids, edges):
    """Directed cycle test (Kahn): True when some stages can never be removed."""
    indegree = {i: 0 for i in ids}
    for _, target in edges:
        indegree[target] += 1
    ready = [i for i in ids if indegree[i] == 0]
    removed = 0
    while ready:
        node = ready.pop()
        removed += 1
        for source, target in edges:
            if source == node:
                indegree[target] -= 1
                if indegree[target] == 0:
                    ready.append(target)
    return removed != len(ids)


def _connected(ids, edges):
    seen, todo = {ids[0]}, [ids[0]]
    while todo:
        node = todo.pop()
        for a, b in edges:
            for here, there in ((a, b), (b, a)):
                if here == node and there not in seen:
                    seen.add(there)
                    todo.append(there)
    return len(seen) == len(ids)


def _check_groups(chart):
    groups = chart["groups"]
    if not isinstance(groups, list) or len(groups) > 3:
        raise ValueError("Process groups must be a list of at most 3.")
    ids = []
    for group in groups:
        keys(group, {"id", "label"}, set(), "process group")
        if not text(group["label"], 40):
            raise ValueError("A process group requires a label.")
        ids.append(ident(group["id"], "Process group"))
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate process group id.")
    return set(ids)


def _check_stage(stage, cycle, group_ids):
    keys(stage, STAGE_REQUIRED, STAGE_OPTIONAL, "process stage")
    ident(stage["id"], "Process stage")
    if not text(stage["label"], 40) or not text(stage["caption"], 60):
        raise ValueError("Every process stage needs a label (<= 40 chars) and a short caption (<= 60).")
    if stage.get("group") is not None and stage["group"] not in group_ids:
        raise ValueError("Process stage group is not defined in groups.")
    has_cell = {"col", "row"} <= stage.keys()
    if cycle and ({"col", "row"} & stage.keys()):
        raise ValueError("Cycle stages are laid out in a ring: omit col/row.")
    if not cycle:
        cell = (stage.get("col"), stage.get("row"))
        if not has_cell or not all(isinstance(v, int) and not isinstance(v, bool)
                                   and 0 <= v <= MAX_GRID for v in cell):
            raise ValueError(f"Flow stages need integer col and row between 0 and {MAX_GRID}.")
        return cell
    return None


def check_process(chart):
    keys(chart, PROCESS_KEYS, set(), "process")
    if chart["chart_type"] != "process" or not text(chart["title"], 120):
        raise ValueError("A process diagram requires chart_type 'process' and a title.")
    if not isinstance(chart["cycle"], bool):
        raise ValueError("Process cycle must be true or false.")
    group_ids = _check_groups(chart)
    stages, cycle = chart["stages"], chart["cycle"]
    if not isinstance(stages, list) or not 3 <= len(stages) <= 12:
        raise ValueError("A process diagram needs 3-12 stages.")
    cells = [_check_stage(s, cycle, group_ids) for s in stages]
    ids = [s["id"] for s in stages]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate process stage id.")
    if not cycle and len(set(cells)) != len(cells):
        raise ValueError("Two process stages share the same grid cell.")
    edges = []
    for edge in chart["edges"] if isinstance(chart["edges"], list) else [None]:
        keys(edge, {"from", "to"}, set(), "process edge")
        if edge["from"] not in ids or edge["to"] not in ids or edge["from"] == edge["to"]:
            raise ValueError("A process edge must join two different existing stages.")
        edges.append((edge["from"], edge["to"]))
    if not edges or len(set(edges)) != len(edges):
        raise ValueError("Process edges must be non-empty and unique.")
    closing = (ids[-1], ids[0])
    for source, target in edges:
        if ids.index(source) > ids.index(target) and not (cycle and (source, target) == closing):
            raise ValueError("Process edges must follow the stage order (only a cycle may close back).")
    if cycle and not all((ids[i], ids[(i + 1) % len(ids)]) in edges for i in range(len(ids))):
        raise ValueError("A cycle needs an edge from every stage to the next, and last to first.")
    if not cycle and _has_cycle(ids, edges):
        raise ValueError("A process with cycle=false must not contain a loop.")
    if not _connected(ids, edges):
        raise ValueError("Every process stage must be connected by edges.")
