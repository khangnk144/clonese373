"""Benchmark scorer plumbing with TEST_ONLY records (not data): labels never come from here."""

from evals.writing_benchmark_live import prediction_of, run_benchmark

BANK = {"wt2-a", "wt2-b"}
CRITERIA = ("task_response", "coherence_cohesion", "lexical_resource",
            "grammatical_range_accuracy")


def record(i, truth, **over):
    base = {"essay_id": f"e{i}", "item_id": "wt2-a", "task_type": "task2", "essay": "x",
            "ground_truth": {"Overall": truth}, "label_status": "teacher_verified",
            "rater": {"name": "TEST_ONLY", "rated_at": "2000-01-01"}}
    return {**base, **over}


def assessment(overall):
    return {"overall_band": overall,
            "criteria": [{"criterion": c, "band": 6} for c in CRITERIA]}


def test_prediction_maps_criteria_names():
    assert prediction_of({"overall_band": 6.5, "criteria": [
        {"criterion": "task_achievement", "band": 7}, {"criterion": "coherence_cohesion", "band": 6},
        {"criterion": "lexical_resource", "band": 6}, {"criterion": "grammatical_range_accuracy",
                                                       "band": 6}]}) == {
        "Overall": 6.5, "Task_Response": 7.0, "Coherence_Cohesion": 6.0, "Lexical_Resource": 6.0,
        "Grammatical_Range_Accuracy": 6.0}


def test_unlabelled_records_run_nothing_and_report_null():
    unverified = [record(i, 6.0, label_status="external_unverified") for i in range(30)]
    calls = []
    report = run_benchmark(unverified, lambda r: calls.append(r) or assessment(6.0), BANK)
    assert calls == [] and report["eligible"] == 0 and report["graded"] == 0
    assert report["metrics"] is None and report["meets_ac6"] is None and report["reason"]


def test_labelled_records_without_a_bank_item_are_listed_not_graded():
    records = [record(i, 6.0, item_id=None) for i in range(12)]
    report = run_benchmark(records, lambda r: assessment(6.0), BANK)
    assert report["eligible"] == 12 and report["graded"] == 0
    assert len(report["eligible_without_bank_item"]) == 12 and report["metrics"] is None


def test_metrics_when_enough_labelled_records():
    records = [record(i, 6.0 if i % 2 else 5.5) for i in range(12)]
    report = run_benchmark(records, lambda r: assessment(6.0), BANK)
    assert report["graded"] == 12 and report["metrics"]["n_overall"] == 12
    assert report["metrics"]["within_0_5"] == 1.0 and report["metrics"]["mae"]["Overall"] == 0.25
    assert report["meets_ac6"] is None and "AC6" in report["reason"]  # < 30 essays
    assert report["metrics_by_task"]["task2"]["n_overall"] == 12
    assert all("essay" not in row for row in report["rows"])


def test_ac6_judged_at_full_size_and_failures_are_recorded():
    records = [record(i, 6.0) for i in range(31)]

    def grade(rec):
        if rec["essay_id"] == "e0":
            raise RuntimeError("model down")
        return assessment(6.0)

    report = run_benchmark(records, grade, BANK)
    assert report["graded"] == 30 and report["failed"] == [
        {"essay_id": "e0", "error_type": "RuntimeError"}]
    assert report["meets_ac6"] is True
    worse = run_benchmark(records, lambda r: assessment(8.0), BANK)
    assert worse["meets_ac6"] is False
