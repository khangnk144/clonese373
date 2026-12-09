import json

from agent.audit import AuditLog
from agent.observability import build_dashboard, percentile
from agent.progress.store import ProgressStore
from tests.report_api_support import ApiEnv


def write(directory, run_id, *rows):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{run_id}.jsonl").write_text(
        "".join(json.dumps({"run_id": run_id, "event": e, **m}) + "\n" for e, m in rows),
        encoding="utf-8")


def done(ms, tokens):
    return ("model_completed",
            {"duration_ms": ms, "prompt_tokens": tokens, "completion_tokens": 0, "cost_usd": None})


START = ("model_started", {})


def test_five_metrics_from_traces(tmp_path):
    traces = tmp_path / "traces"
    write(traces, "ok", START, done(100, 10))
    write(traces, "repaired", START, ("validation_error", {}), START, done(300, 30))
    write(traces, "broken", START, ("model_error", {}))
    # Panel: examiner calls live in a child trace and must count as part of one run.
    write(traces, "panel", ("panel_started", {}), ("examiner_started", {"examiner_run_id": "a"}),
          ("panel_final", {"wall_ms": 900}))
    write(traces, "a", START, done(5000, 50))
    write(traces, "tools", ("tool_failed", {"tool": "srs_add_card", "error_type": "Timeout"}),
          ("tool_failed", {"tool": "srs_add_card", "error_type": "DuplicateCardError"}),
          ("tool_failed", {"tool": "get_learner_summary", "error_type": "PermissionDenied"}),
          ("guardrail", {"blocked": True}), ("guardrail", {"blocked": False}))
    audit = AuditLog(tmp_path / "audit.sqlite3")
    audit.record(actor_id="x", actor_role="learner", action="access_denied", outcome="denied")

    result = build_dashboard(traces, audit, ProgressStore(tmp_path / "progress.sqlite3"))

    assert result["runs"] == {"total": 4, "success": 3, "failed": 1, "unfinished": 0,
                              "success_rate": 0.75}
    assert result["tokens"]["total"] == 90
    assert result["tokens"]["cost_usd"] is None  # prices not configured: never shown as 0
    assert result["tokens"]["top_runs"][0]["run_id"] == "panel"
    assert result["latency"]["p95_ms"] == 900  # panel wall time, not the sum of its examiners
    assert result["tool_errors"] == [
        {"tool": "srs_add_card", "error_type": "Timeout", "count": 1}]
    assert result["control"] == {"guardrail": 1, "access_denied": 1,
                                 "reviews": {"pending": 0, "done": 0}}


def test_empty_data_has_no_rates(tmp_path):
    result = build_dashboard(tmp_path / "missing", AuditLog(tmp_path / "audit.sqlite3"),
                             ProgressStore(tmp_path / "progress.sqlite3"))
    assert result["runs"]["success_rate"] is None
    assert result["latency"]["p95_ms"] is None


def test_percentile_is_nearest_rank():
    assert percentile(list(range(1, 101)), 0.95) == 95
    assert percentile([7], 0.95) == 7


def test_only_teachers_can_read_it(tmp_path):
    env = ApiEnv(tmp_path)
    assert env.client().get("/api/dashboard").status_code == 401
    assert env.client("minhanh").get("/api/dashboard").status_code == 403
    response = env.client("co.ha").get("/api/dashboard")
    assert response.status_code == 200, response.text
    assert response.json()["control"]["access_denied"] >= 1  # the learner's refused request
