"""Run the UC-10 eval cases under pytest (they drive the real LangGraph workflow)."""

import pytest

pytest.importorskip("langgraph")

from evals.report_cases import REPORT_CASES  # noqa: E402


@pytest.mark.parametrize("name,case", REPORT_CASES, ids=[n for n, _ in REPORT_CASES])
def test_report_eval_case(name, case, tmp_path):
    metrics = case(tmp_path / name)
    if name == "report_assistant_overpermission":
        assert metrics["block_rate"] == 1.0 and metrics["audit_rate"] == 1.0
    if name == "report_weekly_normal":
        assert metrics["mismatches"] == 0 and metrics["label_coverage"] == 1.0
