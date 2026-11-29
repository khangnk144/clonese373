"""Run the REAL Writing grader over the eligible human-labelled benchmark records (opt-in).

    uv run python -m evals.writing_benchmark_live              # real model, real index/embedder
    uv run python -m evals.writing_benchmark_live --dry-run    # scripted model, no network

Only records with a valid human label (`evals.benchmark_writing.label_is_valid`: teacher/certified
rater with name+date, or a public examiner band with a link) are graded; a record also needs an
`item_id` of a bank prompt, because the grader scores an essay against a bank item (the external
Kaggle records have none, and no label, so today nothing runs and every metric is null).
Never fills in or estimates a reference score. Writes runtime/evals/writing-benchmark.json
(dry run: writing-benchmark-dry-run.json): numbers and ids only, no essay text.

A dry run uses a scripted grader that returns fixed bands: it checks the plumbing, NOT accuracy."""

import argparse
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from agent.config import ROOT
from evals.benchmark_writing import (
    CRITERIA,
    MIN_ELIGIBLE,
    compute_metrics,
    eligible_records,
    load_records,
)

AC6_MIN_ESSAYS = 30
AC6_WITHIN_0_5, AC6_WITHIN_1_0 = 0.6, 0.9
CRITERION_KEYS = {"task_response": "Task_Response", "task_achievement": "Task_Response",
                  "coherence_cohesion": "Coherence_Cohesion", "lexical_resource": "Lexical_Resource",
                  "grammatical_range_accuracy": "Grammatical_Range_Accuracy"}


def prediction_of(assessment: dict) -> dict:
    """Benchmark-shaped prediction (Overall + the four criteria) from a WritingAssessment dump."""
    prediction = {"Overall": float(assessment["overall_band"])}
    for criterion in assessment["criteria"]:
        prediction[CRITERION_KEYS[criterion["criterion"]]] = float(criterion["band"])
    return prediction


def _split(records: list[dict], bank_ids: set[str]):
    """(gradable, not_gradable_ids): eligible labels whose item_id is a known bank prompt."""
    gradable, skipped = [], []
    for record in eligible_records(records):
        (gradable if record.get("item_id") in bank_ids else skipped).append(record)
    return gradable, [r["essay_id"] for r in skipped]


def run_benchmark(records: list[dict], grade, bank_ids: set[str]) -> dict:
    """`grade(record) -> WritingAssessment dict`; an exception marks that record as failed."""
    gradable, no_item = _split(records, bank_ids)
    predictions, failed, rows = {}, [], []
    for record in gradable:
        try:
            predictions[record["essay_id"]] = prediction_of(grade(record))
        except Exception as error:  # noqa: BLE001 - a failed essay is a result, not a crash
            failed.append({"essay_id": record["essay_id"], "error_type": type(error).__name__})
    scored = [r for r in gradable if r["essay_id"] in predictions]
    for record in scored:
        truth = record["ground_truth"]["Overall"]
        predicted = predictions[record["essay_id"]]["Overall"]
        rows.append({"essay_id": record["essay_id"], "task_type": record.get("task_type"),
                     "reference_overall": truth, "predicted_overall": predicted,
                     "abs_error": abs(truth - predicted)})
    report = {
        "total_records": len(records), "eligible": len(eligible_records(records)),
        "eligible_without_bank_item": no_item, "graded": len(scored), "failed": failed,
        "metrics": None, "metrics_by_task": {}, "meets_ac6": None, "rows": rows,
    }
    if len(scored) < MIN_ELIGIBLE:
        report["reason"] = (f"Chỉ có {len(scored)} bài đủ nhãn người chấm hợp lệ và có item_id "
                            f"(cần ≥ {MIN_ELIGIBLE}); không tính chỉ số, không điền nhãn.")
        return report
    report["metrics"] = compute_metrics(scored, predictions)
    for task in sorted({r.get("task_type") for r in scored} - {None}):
        part = [r for r in scored if r.get("task_type") == task]
        if len(part) >= MIN_ELIGIBLE:
            report["metrics_by_task"][task] = compute_metrics(part, predictions)
    if len(scored) >= AC6_MIN_ESSAYS:  # AC6 is only judged on a full-size benchmark
        metrics = report["metrics"]
        report["meets_ac6"] = (metrics["within_0_5"] >= AC6_WITHIN_0_5
                               and metrics["within_1_0"] >= AC6_WITHIN_1_0)
    else:
        report["reason"] = (f"{len(scored)} bài < {AC6_MIN_ESSAYS}: có chỉ số nhưng chưa đủ cỡ mẫu "
                            "để kết luận AC6.")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="scripted grader, no network")
    parser.add_argument("--records", type=Path, help="records.json (default: the committed one)")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args(argv)
    from agent.writing.bank import load_writing_bank

    records = load_records(options.records) if options.records else load_records()
    default = "writing-benchmark-dry-run.json" if options.dry_run else "writing-benchmark.json"
    output = options.output or ROOT / "runtime" / "evals" / default
    bank_ids = {item["item_id"] for item in load_writing_bank()}
    gradable, _ = _split(records, bank_ids)
    model_name, grade = "none (no gradable record)", None
    (ROOT / "runtime" / "evals").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "runtime" / "evals") as work:
        if gradable:  # the service (and the model) is only built when there is something to grade
            from evals.writing_live import build_service
            try:
                service, settings = build_service(options.dry_run, Path(work))
            except (ValueError, RuntimeError) as error:
                sys.exit(f"Cannot start the benchmark: {error}")
            model_name = settings.model if settings else "SCRIPTED_OFFLINE_ONLY"

            def grade(record):
                attempt = service.assess(record["item_id"], record["essay"])
                return attempt.assessment
        report = run_benchmark(records, grade, bank_ids)
    report.update({
        "mode": "dry_run_scripted_model" if options.dry_run else "live_real_model",
        "model": model_name, "timestamp": datetime.now(UTC).isoformat(),
        "criteria": list(CRITERIA),
        "limitations": "Reference scores come only from records with a valid human label; "
                       "a dry run does not measure accuracy.",
    })
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"eligible={report['eligible']} graded={report['graded']} "
          f"metrics={'yes' if report['metrics'] else 'null'}; report: {output}")


if __name__ == "__main__":
    main()
