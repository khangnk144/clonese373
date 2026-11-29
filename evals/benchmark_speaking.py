"""Speaking benchmark: role-play transcripts graded by a teacher, and the +-1.0 agreement metric.

The transcripts in benchmarks/speaking/transcripts.json are team role-plays whose `intended_level`
is a design target, NOT a reference score. A record counts only when a teacher / certified rater has
filled `teacher_scores` (with Overall), `rater` (name, rated_at) and set label_status to
"teacher_verified". Until then `evaluate` returns {"eligible": n, "metrics": None, "reason": ...}.
Stdlib only; importable without fastapi/langgraph.
"""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_TRANSCRIPTS = Path(__file__).parent / "benchmarks" / "speaking" / "transcripts.json"
MIN_ELIGIBLE = 10  # assignment 2.3: at least 10 transcripts graded by a teacher


def load_transcripts(path: Path | str = DEFAULT_TRANSCRIPTS) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def label_is_valid(record: dict) -> bool:
    scores = record.get("teacher_scores") or {}
    rater = record.get("rater") or {}
    return (record.get("label_status") == "teacher_verified" and scores.get("overall") is not None
            and all(str(rater.get(k) or "").strip() for k in ("name", "rated_at")))


def compute_metrics(records: list[dict], predictions: dict) -> dict:
    """predictions: transcript_id -> {"overall": band}. Share within +-1.0 (and +-0.5) and MAE."""
    pairs = []
    for r in records:
        pred = (predictions.get(r["transcript_id"]) or {}).get("overall")
        if pred is not None:
            pairs.append((float(r["teacher_scores"]["overall"]), float(pred)))
    n = len(pairs)
    return {
        "n": n,
        "mae_overall": sum(abs(t - p) for t, p in pairs) / n if n else None,
        "within_0_5": sum(abs(t - p) <= 0.5 for t, p in pairs) / n if n else None,
        "within_1_0": sum(abs(t - p) <= 1.0 for t, p in pairs) / n if n else None,
    }


def evaluate(records: list[dict], predictions: dict | None = None) -> dict:
    good = [r for r in records if label_is_valid(r)]
    result = {"eligible": len(good), "total_transcripts": len(records), "metrics": None}
    if len(good) < MIN_ELIGIBLE:
        result["reason"] = (
            f"Chỉ có {len(good)}/{len(records)} transcript đã được giáo viên chấm (cần ≥ "
            f"{MIN_ELIGIBLE}); chưa tính chỉ số. Xem evals/benchmarks/speaking/README.md.")
        return result
    if not predictions:
        result["reason"] = "Chưa có dự đoán của agent (predictions) để so sánh."
        return result
    result["metrics"] = compute_metrics(good, predictions)
    return result


def main(argv: list[str]) -> int:
    predictions = json.loads(Path(argv[0]).read_text(encoding="utf-8")) if argv else None
    print(json.dumps(evaluate(load_transcripts(), predictions), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
