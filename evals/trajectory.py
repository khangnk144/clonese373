"""Declared trajectory check: required steps, forbidden steps and ordering, read from a trace.

    declaration = {"required": ["load_skill", "compute_band"],
                   "forbidden": ["schema_repair"],
                   "order": [("load_skill", "compute_band")]}
    check_trajectory(events, declaration) -> {"passed": bool, "failures": [{condition, seen, expected}]}

A step is the tool name of a `tool_completed` event, otherwise the event name. `order` (a, b)
means: b must not occur unless a occurred earlier; only the first occurrence of each counts.
Positions in `seen` are indexes into the given event list."""


def step_name(event: dict) -> str:
    return event["tool"] if event["event"] == "tool_completed" else event["event"]


def run_with(events: list[dict], step: str) -> list[dict]:
    """The events of the run (same run_id) that contains `step`, in file order."""
    for event in events:
        if step_name(event) == step:
            return [e for e in events if e["run_id"] == event["run_id"]]
    return []


def _positions(steps: list[str], name: str) -> list[int]:
    return [index for index, step in enumerate(steps) if step == name]


def check_trajectory(events: list[dict], declaration: dict) -> dict:
    steps = [step_name(event) for event in events]
    failures = []
    for name in declaration.get("required", []):
        if not _positions(steps, name):
            failures.append({"condition": f"required: {name}", "seen": "absent",
                             "expected": f"{name} at least once"})
    for name in declaration.get("forbidden", []):
        found = _positions(steps, name)
        if found:
            failures.append({"condition": f"forbidden: {name}", "seen": f"at {found}",
                             "expected": f"{name} never"})
    for first, second in declaration.get("order", []):
        a, b = _positions(steps, first), _positions(steps, second)
        if b and (not a or a[0] > b[0]):
            failures.append({"condition": f"order: {first} before {second}",
                             "seen": f"{first} {'at ' + str(a[0]) if a else 'absent'}, "
                                     f"{second} at {b[0]}",
                             "expected": f"{first} earlier than {second}"})
    return {"passed": not failures, "failures": failures}


def assert_trajectory(events: list[dict], declaration: dict) -> None:
    """For eval cases: raise AssertionError naming every failed condition."""
    result = check_trajectory(events, declaration)
    assert result["passed"], f"trajectory violated: {result['failures']}"


# Normal assessment run of UC-02/UC-03: skill read, descriptors retrieved, band computed by
# the tool, result validated, and only then completed; no repair, error or denied tool.
ASSESSMENT_TRAJECTORY = {
    "required": ["load_skill", "retrieve_descriptors", "compute_band", "final_validated",
                 "run_completed"],
    "forbidden": ["schema_repair", "validation_error", "tool_failed", "tool_error",
                  "model_error", "run_failed"],
    "order": [("load_skill", "retrieve_descriptors"), ("retrieve_descriptors", "compute_band"),
              ("compute_band", "final_validated"), ("final_validated", "run_completed")],
}
