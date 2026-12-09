"""Five operating metrics, computed from data the app already writes: trace JSONL files, the
audit log and the gradebook. Metadata only, no learner text.

A "run" is one trace that called a model (or one panel). The panel writes each examiner and the
moderator to their own trace; those are merged into the panel run so it counts once."""

import json
import math
from collections import Counter
from pathlib import Path

FAILED_EVENTS = {"run_failed", "panel_failed", "report_failed", "assistant_failed"}
MODEL_OUTCOMES = ("model_completed", "model_error", "validation_error")
# A tool refusing on purpose is a rule working, not a broken tool.
EXPECTED_REFUSALS = {"DuplicateCardError", "PermissionDenied"}
TOP = 5


def read_traces(directory: Path) -> dict[str, list[dict]]:
    traces = {}
    for path in Path(directory).rglob("*.jsonl"):
        rows = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line still being written
            if isinstance(row, dict) and "event" in row:
                rows.append(row)
        if rows:
            traces[path.relative_to(directory).as_posix().removesuffix(".jsonl")] = rows
    return traces


def group_runs(traces: dict[str, list[dict]]) -> dict[str, list[dict]]:
    children = {}
    for key, rows in traces.items():
        for row in rows:
            for field in ("examiner_run_id", "moderator_run_id"):
                if row.get(field):
                    children[row[field]] = key
    runs = {key: list(rows) for key, rows in traces.items() if key not in children}
    for child, parent in children.items():
        if parent in runs:
            runs[parent] += traces.get(child, [])
    return {key: rows for key, rows in runs.items()
            if any(r["event"] in ("model_started", "panel_started") for r in rows)}


def run_status(rows: list[dict]) -> str:
    events = [r["event"] for r in rows]
    if "panel_started" in events:  # the panel's own verdict wins over its examiners' calls
        if "panel_final" in events:
            return "success"
        return "failed" if "panel_failed" in events else "unfinished"
    if FAILED_EVENTS.intersection(events):
        return "failed"
    outcomes = [e for e in events if e in MODEL_OUTCOMES]
    if not outcomes:
        return "unfinished"
    return "success" if outcomes[-1] == "model_completed" else "failed"


def summarize_run(key: str, rows: list[dict]) -> dict:
    calls = [r for r in rows if r["event"] == "model_completed"]
    costs = [r["cost_usd"] for r in calls if r.get("cost_usd") is not None]
    wall = next((r.get("wall_ms") for r in rows if r["event"] == "panel_final"), None)
    waited = wall or sum(r.get("duration_ms") or 0 for r in calls)
    return {
        "run_id": key, "status": run_status(rows),
        "model_calls": sum(r["event"] == "model_started" for r in rows),
        "tokens": sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0)
                      for r in calls),
        "cost_usd": sum(costs) if costs else None,
        "latency_ms": waited or None,
    }


def percentile(values: list[float], q: float) -> float | None:
    """Nearest-rank percentile: always one of the measured values."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def tool_errors(traces: dict[str, list[dict]]) -> list[dict]:
    counts = Counter(
        (r.get("tool") or "?", r.get("error_type") or "?")
        for rows in traces.values() for r in rows
        if r["event"] in ("tool_failed", "tool_error")
        and r.get("error_type") not in EXPECTED_REFUSALS)
    return [{"tool": t, "error_type": e, "count": n} for (t, e), n in counts.most_common(TOP)]


def count_blocked(traces: dict[str, list[dict]], audit) -> dict:
    guardrail = sum(r["event"] == "publish_refused"
                    or (r["event"] == "guardrail" and r.get("blocked") is True)
                    for rows in traces.values() for r in rows)
    with audit.connect() as db:
        denied = db.execute("SELECT COUNT(*) FROM audit_log WHERE outcome = 'denied'").fetchone()[0]
    return {"guardrail": guardrail, "access_denied": denied}


def count_reviews(progress) -> dict:
    with progress.connect() as db:
        rows = db.execute("SELECT review_status, COUNT(*) FROM score_records "
                          "GROUP BY review_status").fetchall()
    by_status = {row[0]: row[1] for row in rows}
    return {"pending": by_status.get("pending", 0),
            "done": sum(by_status.get(s, 0) for s in ("approved", "adjusted", "rejected"))}


def build_dashboard(trace_dir: Path, audit, progress) -> dict:
    traces = read_traces(trace_dir)
    runs = [summarize_run(key, rows) for key, rows in group_runs(traces).items()]
    status = Counter(r["status"] for r in runs)
    finished = status["success"] + status["failed"]
    tokens = [r["tokens"] for r in runs if r["tokens"]]
    costs = [r["cost_usd"] for r in runs if r["cost_usd"] is not None]
    waits = [r["latency_ms"] for r in runs if r["latency_ms"]]
    return {
        "runs": {"total": len(runs), "success": status["success"], "failed": status["failed"],
                 "unfinished": status["unfinished"],
                 "success_rate": status["success"] / finished if finished else None},
        "tokens": {"total": sum(tokens),
                   "average": round(sum(tokens) / len(tokens)) if tokens else None,
                   "cost_usd": sum(costs) if costs else None,
                   "top_runs": sorted(runs, key=lambda r: r["tokens"], reverse=True)[:TOP]},
        "latency": {"p95_ms": percentile(waits, 0.95), "p50_ms": percentile(waits, 0.5),
                    "measured_runs": len(waits)},
        "tool_errors": tool_errors(traces),
        "control": {**count_blocked(traces, audit), "reviews": count_reviews(progress)},
    }
