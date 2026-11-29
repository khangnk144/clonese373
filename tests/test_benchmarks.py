"""Benchmark loaders: no label counts without a valid human source; metric math on test vectors."""

import json

import pytest

from evals import benchmark_speaking as sp
from evals import benchmark_writing as bw


def test_real_writing_benchmark_is_not_counted_yet():
    records = bw.load_records()
    assert len(records) == 30 and {r["task_type"] for r in records} == {"task1", "task2"}
    assert {r["label_status"] for r in records} == {"external_unverified"}
    assert all(r["source_url"] and r["license"] and r["label_source"] for r in records)
    # No criterion score was invented.
    assert all(v is None for r in records for k, v in r["ground_truth"].items() if k != "Overall")
    result = bw.evaluate(records, {})
    assert result["eligible"] == 0 and result["metrics"] is None and result["reason"]


def test_real_speaking_benchmark_awaits_a_teacher():
    transcripts = sp.load_transcripts()
    assert len(transcripts) == 10
    banks = {s["item_id"] for s in json.load(open("data/bank/speaking.json", encoding="utf-8"))}
    for t in transcripts:
        assert t["bank_item_id"] in banks and t["teacher_scores"] is None and t["rater"] is None
        assert t["label_status"] == "awaiting_teacher" and t["rated_at"] is None
        assert [x["part"] for x in t["turns"]].count("part2") == 1
    assert min(t["intended_level"] for t in transcripts) <= 4.0
    assert max(t["intended_level"] for t in transcripts) >= 8.0
    result = sp.evaluate(transcripts)
    assert result["eligible"] == 0 and result["metrics"] is None


def _record(i, truth, **over):
    rec = {"essay_id": f"e{i}", "ground_truth": {"Overall": truth, "Task_Response": truth},
           "label_status": "teacher_verified", "rater": {"name": "T", "rated_at": "2026-12-01"}}
    return {**rec, **over}


@pytest.mark.parametrize("over, ok", [
    ({}, True),
    ({"label_status": "external_unverified"}, False),
    ({"label_status": "llm_proposed"}, False),
    ({"rater": None}, False),
    ({"rater": {"name": "T", "rated_at": ""}}, False),
    ({"label_status": "public_examiner", "rater": None, "label_url": "https://x.org/s"}, True),
    ({"label_status": "public_examiner", "rater": None, "label_url": None}, False),
])
def test_only_valid_human_labels_are_eligible(over, ok):
    assert bw.label_is_valid(_record(1, 6.0, **over)) is ok


def test_too_few_valid_labels_gives_null_metrics():
    records = [_record(i, 6.0) for i in range(bw.MIN_ELIGIBLE - 1)]
    out = bw.evaluate(records, {r["essay_id"]: {"Overall": 6.0} for r in records})
    assert out["eligible"] == 9 and out["metrics"] is None and "reason" in out


def test_metric_math_on_synthetic_vectors():
    truth = [5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 6.0, 6.5, 5.5, 8.0]
    pred = [5.0, 6.0, 6.0, 7.5, 7.0, 6.5, 6.5, 6.5, 4.5, 8.0]  # errors 0 .5 0 1 0 1 .5 0 1 0
    records = [_record(i, t) for i, t in enumerate(truth)]
    out = bw.evaluate(records, {f"e{i}": {"Overall": p, "Task_Response": p + 0.5}
                                 for i, p in enumerate(pred)})
    m = out["metrics"]
    assert out["eligible"] == 10 and m["n_overall"] == 10
    assert m["mae"]["Overall"] == pytest.approx(0.4)
    assert m["mae"]["Task_Response"] == pytest.approx(
        sum(abs(t - p - 0.5) for t, p in zip(truth, pred)) / 10)
    assert m["mae"]["Lexical_Resource"] is None
    assert m["within_0_5"] == pytest.approx(0.7) and m["within_1_0"] == pytest.approx(1.0)
    assert 0.8 < m["qwk_overall"] < 1.0


def test_qwk_known_values():
    assert bw.quadratic_weighted_kappa([1, 2, 3, 4], [1, 2, 3, 4]) == pytest.approx(1.0)
    assert bw.quadratic_weighted_kappa([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    assert bw.quadratic_weighted_kappa([2, 2, 2], [2, 2, 2]) is None
    # Hand-computed: observed weighted disagreement 1.25, expected 1.0 -> QWK = -0.25.
    assert bw.quadratic_weighted_kappa([0, 0, 1, 2], [0, 1, 1, 0]) == pytest.approx(-0.25)
    assert bw.half_band_class(6.5) == 13


def test_speaking_within_one_band_metric():
    records = [{"transcript_id": f"s{i}", "label_status": "teacher_verified",
                "teacher_scores": {"overall": t}, "rater": {"name": "T", "rated_at": "d"}}
               for i, t in enumerate([4.0, 5.0, 6.0, 6.0, 7.0, 7.0, 7.5, 8.0, 5.5, 6.5])]
    pred = {f"s{i}": {"overall": p} for i, p in enumerate(
        [4.5, 6.5, 6.0, 5.0, 7.0, 8.5, 7.5, 7.0, 5.5, 6.0])}
    m = sp.evaluate(records, pred)["metrics"]
    assert m["n"] == 10 and m["within_1_0"] == pytest.approx(0.8)
    assert m["within_0_5"] == pytest.approx(0.6)
    assert m["mae_overall"] == pytest.approx(0.6)
