"""UC-07 acceptance 4: single grader (UC-02 = examiner A alone) vs the two-examiner panel.

Usage:
    python -m evals.panel_compare                 # report on the benchmark (no model calls)
    python -m evals.panel_compare --live          # run the panel on labelled records (needs LLM)
    python -m evals.panel_compare --dry-run       # scripted demo of the table, NOT real results

Only records with a VERIFIED human reference count (see `verified_reference`). Today none do, so
the real report has `null` metrics and a `reason`. Reference scores are never invented: the
dry-run uses clearly marked synthetic labels on test-only essays and says so in every output.
"""

import argparse
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from agent.config import ROOT

DEFAULT_RECORDS = ROOT / "evals" / "benchmarks" / "writing" / "records.json"
NO_LABELS_REASON = (
    "Chưa có bản ghi nào có điểm chuẩn đã xác minh (cần `reference` gồm overall + người chấm "
    "(rater) + ngày (rated_on), hoặc overall + source_url + examiner_band=true). "
    "Không bịa điểm chuẩn; nhờ giáo viên/rater có chứng chỉ điền, rồi chạy lại với --live."
)
DRY_RUN_BANNER = ("DRY-RUN: nhãn dưới đây là GIẢ LẬP cho bài test-only, chỉ để minh hoạ bảng. "
                  "KHÔNG phải kết quả thật, KHÔNG được dùng làm bằng chứng MAE.")


def verified_reference(record: dict) -> float | None:
    """The record's human reference overall band, or None when it is not verifiable.

    Accepted provenance (anything else, including a bare `ground_truth.Overall`, is ignored):
    `reference = {"overall": 6.5, "rater": "<name>", "rated_on": "YYYY-MM-DD"}` or
    `reference = {"overall": 6.5, "source_url": "https://...", "examiner_band": true}`."""
    reference = record.get("reference")
    if not isinstance(reference, dict):
        return None
    overall = reference.get("overall")
    if isinstance(overall, bool) or not isinstance(overall, (int, float)):
        return None
    if not 1 <= overall <= 9 or overall * 2 != int(overall * 2):
        return None
    named = bool(str(reference.get("rater") or "").strip()) and bool(
        str(reference.get("rated_on") or "").strip())
    public = bool(str(reference.get("source_url") or "").strip()) and (
        reference.get("examiner_band") is True)
    return float(overall) if named or public else None


def error_metrics(pairs: list[tuple[float, float]]) -> dict:
    """pairs of (reference, predicted); every metric is None when there are no pairs."""
    n = len(pairs)
    if not n:
        return {"n": 0, "mae": None, "within_0_5": None, "within_1_0": None}
    errors = [abs(ref - pred) for ref, pred in pairs]
    return {"n": n, "mae": round(sum(errors) / n, 3),
            "within_0_5": round(sum(e <= 0.5 for e in errors) / n, 3),
            "within_1_0": round(sum(e <= 1.0 for e in errors) / n, 3)}


def _mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 4) if values else None


def compare(rows: list[dict]) -> dict:
    """rows: {record_id, reference, single_overall, panel_overall|None, status, single_cost_usd,
    panel_cost_usd, single_latency_ms, panel_latency_ms, moderator_called}."""
    if not rows:
        return {"labelled_records": 0, "single": None, "panel": None, "reason": NO_LABELS_REASON,
                "panel_mae_le_single": None}
    finals = [r for r in rows if r["panel_overall"] is not None]
    single_all = error_metrics([(r["reference"], r["single_overall"]) for r in rows])
    single_same = error_metrics([(r["reference"], r["single_overall"]) for r in finals])
    panel = error_metrics([(r["reference"], r["panel_overall"]) for r in finals])
    wins = None if panel["mae"] is None else panel["mae"] <= single_same["mae"]
    return {
        "labelled_records": len(rows), "reason": None,
        "single": {**single_all, "mean_cost_usd": _mean(r["single_cost_usd"] for r in rows),
                   "mean_latency_ms": _mean(r["single_latency_ms"] for r in rows)},
        "single_on_panel_final_subset": single_same,
        "panel": {**panel, "mean_cost_usd": _mean(r["panel_cost_usd"] for r in rows),
                  "mean_latency_ms": _mean(r["panel_latency_ms"] for r in rows),
                  "escalated_to_teacher": sum(r["status"] == "escalated_to_teacher" for r in rows),
                  "moderator_call_rate": round(
                      sum(r["moderator_called"] for r in rows) / len(rows), 3)},
        "panel_mae_le_single": wins,
    }


def render_table(report: dict) -> str:
    if not report["labelled_records"]:
        return "MAE / chi phí / độ trễ: null\nLý do: " + report["reason"]

    def fmt(value):
        return "null" if value is None else str(value)

    lines = ["| Chỉ số | Chấm đơn (giám khảo A) | Hội đồng |", "| --- | --- | --- |"]
    single, panel = report["single"], report["panel"]
    for label, key in (("Số bài (n)", "n"), ("MAE", "mae"), ("Trong ±0,5", "within_0_5"),
                       ("Trong ±1,0", "within_1_0"), ("Chi phí TB (USD)", "mean_cost_usd"),
                       ("Độ trễ TB (ms)", "mean_latency_ms")):
        lines.append(f"| {label} | {fmt(single[key])} | {fmt(panel[key])} |")
    lines.append(f"| MAE chấm đơn trên đúng tập bài hội đồng chốt | "
                 f"{fmt(report['single_on_panel_final_subset']['mae'])} | |")
    lines.append(f"| Chuyển giáo viên / tỉ lệ gọi moderator | | "
                 f"{panel['escalated_to_teacher']} / {panel['moderator_call_rate']} |")
    lines.append(f"Hội đồng MAE <= chấm đơn: {fmt(report['panel_mae_le_single'])}")
    return "\n".join(lines)


def _row(record_id, reference, result) -> dict:
    single = result.examiners[0]
    cost = result.cost
    return {
        "record_id": record_id, "reference": reference, "status": result.status,
        "single_overall": single.overall_band, "panel_overall": result.final_overall,
        "single_cost_usd": single.usage.cost_usd, "panel_cost_usd": cost.estimated_usd,
        "single_latency_ms": single.usage.latency_ms, "panel_latency_ms": cost.wall_ms,
        "moderator_called": result.moderator_called,
    }


def run_live(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """Run the real panel on labelled records that name a bank item. Returns (rows, skipped)."""
    from agent.panel.model_config import default_model_factories
    from agent.panel.service import PanelService

    service = PanelService(default_model_factories())
    rows, skipped = [], []
    for record in records:
        reference = verified_reference(record)
        if reference is None:
            continue
        if not record.get("item_id"):
            skipped.append({"record_id": record.get("essay_id"),
                            "reason": "bản ghi chưa gắn item_id của đề trong ngân hàng"})
            continue
        result = service.run(record["item_id"], record["essay"]).result
        rows.append(_row(record.get("essay_id"), reference, result))
    return rows, skipped


# Synthetic, clearly fake labels for TEST_ONLY essays: they only exercise the table layout.
DRY_RUN_SCENARIOS = [  # (A bands, B bands, fake label)
    ((6, 6, 6, 6), (6, 6, 6, 6), 6.0), ((7, 7, 7, 7), (6, 6, 6, 6), 6.5),
    ((5, 5, 5, 5), (6, 6, 6, 6), 5.5), ((6, 6, 6, 6), (6, 6, 7, 6), 6.5),
    ((7, 7, 7, 7), (5, 5, 5, 5), 6.0),
]


def run_dry() -> list[dict]:
    from evals import writing_essays as essays
    from evals.panel_fixtures import make_panel_service

    rows = []
    with tempfile.TemporaryDirectory(prefix="panel-dry-") as temp:
        for index, (bands_a, bands_b, label) in enumerate(DRY_RUN_SCENARIOS):
            service = make_panel_service(Path(temp) / str(index), bands_a=bands_a, bands_b=bands_b)
            result = service.run(essays.T2_ITEM, essays.NORMAL_T2).result
            rows.append(_row(f"DRY_RUN_SYNTHETIC_{index + 1}", label, result))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="UC-07: chấm đơn vs hội đồng (MAE, chi phí, độ trễ)")
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS)
    parser.add_argument("--live", action="store_true", help="chạy hội đồng thật (cần model)")
    parser.add_argument("--dry-run", action="store_true", help="minh hoạ bảng bằng model giả lập")
    parser.add_argument("--output", type=Path, default=None,
                        help="mặc định runtime/evals/panel_compare[_dry_run].json")
    options = parser.parse_args(argv)
    skipped, mode = [], "report"
    if options.dry_run:
        mode, rows = "dry_run_synthetic", run_dry()
        print(DRY_RUN_BANNER)
    else:
        records = json.loads(options.records.read_text(encoding="utf-8"))
        labelled = [r for r in records if verified_reference(r) is not None]
        if options.live and labelled:
            mode = "live"
            rows, skipped = run_live(records)
        else:
            rows = []
            if labelled:
                print(f"Có {len(labelled)} bản ghi có nhãn đã xác minh; thêm --live để chạy.",
                      file=sys.stderr)
    report = {"mode": mode, "timestamp": datetime.now(UTC).isoformat(),
              "real_labels": mode == "live", "skipped": skipped,
              "banner": DRY_RUN_BANNER if mode == "dry_run_synthetic" else None,
              **compare(rows), "rows": rows}
    if mode == "report" and options.records.exists():
        report["records_total"] = len(json.loads(options.records.read_text(encoding="utf-8")))
    suffix = "_dry_run" if options.dry_run else ""
    options.output = options.output or ROOT / f"runtime/evals/panel_compare{suffix}.json"
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(render_table(report))
    print(f"Kết quả: {options.output}")


if __name__ == "__main__":
    main()
