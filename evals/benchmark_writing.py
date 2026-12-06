"""Writing benchmark: loader and agreement metrics against HUMAN reference scores only.

Rule 1.5.3: a reference score counts only when it comes from a teacher / certified rater (name and
date recorded) or from a public sample with an examiner band and a link. Never from an LLM and not
from a dataset whose labelling is unknown. This module therefore counts a record only when:
  * label_status == "teacher_verified" and rater has name and rated_at, or
  * label_status == "public_examiner" and label_url is an http(s) link,
and the record carries a ground_truth Overall. With fewer than MIN_ELIGIBLE such records it returns
{"eligible": n, "metrics": None, "reason": ...}. It never fills in or estimates labels.

Importable without fastapi/langgraph (stdlib only). Predictions are a dict
essay_id -> {"Overall": 6.5, "Task_Response": ..., ...} produced by the grading agent.
"""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_RECORDS = Path(__file__).parent / "benchmarks" / "writing" / "records.json"
CRITERIA = ("Task_Response", "Coherence_Cohesion", "Lexical_Resource",
            "Grammatical_Range_Accuracy")
SCORES = (*CRITERIA, "Overall")
MIN_ELIGIBLE = 10
VALID_STATUSES = ("teacher_verified", "public_examiner")


def load_records(path: Path | str = DEFAULT_RECORDS) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def label_is_valid(record: dict) -> bool:
    """True only for a human label with a recorded rater/date or a public examiner link."""
    truth = record.get("ground_truth") or {}
    if truth.get("Overall") is None:
        return False
    status = record.get("label_status")
    if status == "teacher_verified":
        rater = record.get("rater") or {}
        return all(str(rater.get(k) or "").strip() for k in ("name", "rated_at"))
    if status == "public_examiner":
        return str(record.get("label_url") or "").startswith(("http://", "https://"))
    return False


def eligible_records(records: list[dict]) -> list[dict]:
    return [r for r in records if label_is_valid(r)]


def half_band_class(band: float) -> int:
    return round(band * 2)


def quadratic_weighted_kappa(a: list[int], b: list[int]) -> float | None:
    """QWK between two integer class lists; None when it is undefined (no variation at all)."""
    if len(a) != len(b) or not a:
        return None
    lo, hi = min(a + b), max(a + b)
    k = hi - lo + 1
    if k < 2:
        return None
    n = len(a)
    observed = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        observed[x - lo][y - lo] += 1
    hist_a = [sum(row) for row in observed]
    hist_b = [sum(observed[i][j] for i in range(k)) for j in range(k)]
    num = den = 0.0
    for i in range(k):
        for j in range(k):
            weight = (i - j) ** 2 / (k - 1) ** 2
            num += weight * observed[i][j]
            den += weight * hist_a[i] * hist_b[j] / n
    return None if den == 0 else 1 - num / den


def _pairs(records: list[dict], predictions: dict, name: str) -> list[tuple[float, float]]:
    pairs = []
    for r in records:
        truth = (r.get("ground_truth") or {}).get(name)
        pred = (predictions.get(r["essay_id"]) or {}).get(name)
        if truth is not None and pred is not None:
            pairs.append((float(truth), float(pred)))
    return pairs


def compute_metrics(records: list[dict], predictions: dict) -> dict:
    """MAE per score, share within +-0.5 / +-1.0 and QWK (half-band classes) for Overall."""
    mae = {}
    for name in SCORES:
        pairs = _pairs(records, predictions, name)
        mae[name] = (sum(abs(t - p) for t, p in pairs) / len(pairs)) if pairs else None
    overall = _pairs(records, predictions, "Overall")
    n = len(overall)
    return {
        "n_overall": n,
        "mae": mae,
        "within_0_5": sum(abs(t - p) <= 0.5 for t, p in overall) / n if n else None,
        "within_1_0": sum(abs(t - p) <= 1.0 for t, p in overall) / n if n else None,
        "qwk_overall": quadratic_weighted_kappa(
            [half_band_class(t) for t, _ in overall], [half_band_class(p) for _, p in overall]),
    }


def evaluate(records: list[dict], predictions: dict | None = None) -> dict:
    """Metrics over eligible records; {"eligible", "metrics": None, "reason"} if not computable."""
    good = eligible_records(records)
    result = {"eligible": len(good), "total_records": len(records), "metrics": None}
    if len(good) < MIN_ELIGIBLE:
        result["reason"] = (
            f"Chỉ có {len(good)}/{len(records)} bài có nhãn người chấm hợp lệ "
            f"(cần ≥ {MIN_ELIGIBLE}); chưa tính chỉ số. Xem evals/benchmarks/writing/README.md.")
        return result
    if not predictions:
        result["reason"] = "Chưa có dự đoán của agent (predictions) để so sánh."
        return result
    result["metrics"] = compute_metrics(good, predictions)
    return result


def main(argv: list[str]) -> int:
    predictions = json.loads(Path(argv[0]).read_text(encoding="utf-8")) if argv else None
    print(json.dumps(evaluate(load_records(), predictions), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))
