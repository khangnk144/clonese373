import json

import pytest

from evals.panel_compare import NO_LABELS_REASON, compare, error_metrics, main, verified_reference


@pytest.mark.parametrize("record,expected", [
    ({}, None),
    ({"ground_truth": {"Overall": 6.5}}, None),                       # no provenance
    ({"reference": {"overall": 6.5}}, None),
    ({"reference": {"overall": 6.5, "rater": "Cô A"}}, None),         # missing date
    ({"reference": {"overall": 6.5, "rater": "Cô A", "rated_on": "2026-11-01"}}, 6.5),
    ({"reference": {"overall": 7, "source_url": "https://x.example/s",
                    "examiner_band": True}}, 7.0),
    ({"reference": {"overall": 7, "source_url": "https://x.example/s"}}, None),
    ({"reference": {"overall": 6.3, "rater": "A", "rated_on": "d"}}, None),   # not a half band
    ({"reference": {"overall": True, "rater": "A", "rated_on": "d"}}, None),
])
def test_only_verified_references_count(record, expected):
    assert verified_reference(record) == expected


def test_error_metrics():
    assert error_metrics([]) == {"n": 0, "mae": None, "within_0_5": None, "within_1_0": None}
    got = error_metrics([(6.0, 6.0), (6.0, 6.5), (6.0, 7.5)])
    assert got == {"n": 3, "mae": 0.667, "within_0_5": 0.667, "within_1_0": 0.667}


def test_no_labels_gives_null_with_a_reason():
    report = compare([])
    assert report["single"] is None and report["panel"] is None
    assert report["reason"] == NO_LABELS_REASON and report["panel_mae_le_single"] is None


def row(ref, single, panel, status="consensus", called=False):
    return {"record_id": "r", "reference": ref, "single_overall": single, "panel_overall": panel,
            "status": status, "single_cost_usd": 0.01, "panel_cost_usd": 0.03,
            "single_latency_ms": 100, "panel_latency_ms": 250, "moderator_called": called}


def test_compare_uses_the_same_subset_and_counts_escalations():
    report = compare([row(6.0, 7.0, 6.5, "moderated", True),
                      row(6.0, 6.0, None, "escalated_to_teacher"), row(6.5, 6.5, 6.5)])
    assert report["panel"]["n"] == 2 and report["single"]["n"] == 3
    assert report["single_on_panel_final_subset"]["mae"] == 0.5
    assert report["panel"]["mae"] == 0.25 and report["panel_mae_le_single"] is True
    assert report["panel"]["escalated_to_teacher"] == 1
    assert report["panel"]["moderator_call_rate"] == 0.333
    assert report["panel"]["mean_cost_usd"] == 0.03


def test_cli_without_verified_labels_reports_null(tmp_path, capsys):
    records = tmp_path / "records.json"
    records.write_text(json.dumps(
        [{"essay_id": "x", "essay": "e", "ground_truth": {"Overall": 6.5}}]))
    out = tmp_path / "r.json"
    main(["--records", str(records), "--output", str(out)])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["single"] is None and data["panel"] is None and data["real_labels"] is False
    assert data["records_total"] == 1 and "null" in capsys.readouterr().out
