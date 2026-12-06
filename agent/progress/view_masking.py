"""Hide bands from learner-facing UC-02 / UC-03 / UC-07 views when the record forbids it.

Input is the JSON dict of the view; the result is a copy. Teacher views are not masked.
The visible band comes from the ProgressStore record (`mask_band`): pending and rejected
records show no band at all, adjusted records show the teacher's overall band."""

import copy

from agent.progress.masking import mask_band
from agent.progress.models import ScoreRecord

REVIEW_KEY = "band_review"


# Stand-in "pending" record for views that must hide every band (nested assessments, events).
HIDDEN_RECORD = ScoreRecord(
    record_id="-", learner_id="-", skill="writing", uc="uc07", attempt_ref="-", ai_band=1.0,
    review_status="pending", created_at=0.0)


def _review(mask: dict) -> dict:
    return {"band": mask["band"], "band_source": mask["band_source"], "label": mask["label"],
            "band_hidden": mask["band"] is None}


def _blank_bands(items) -> None:
    for item in items or []:
        if isinstance(item, dict) and item.get("band") is not None:
            item["band"] = None


def mask_assessment(assessment: dict | None, record: ScoreRecord | None) -> dict | None:
    """UC-02 / UC-03 assessment dict (`overall_band`, `criteria[].band`)."""
    if not assessment or record is None:
        return assessment
    mask = mask_band(record)
    out = copy.deepcopy(assessment)
    out[REVIEW_KEY] = _review(mask)
    if mask["band"] is None:
        out["overall_band"] = None
        _blank_bands(out.get("criteria"))
    elif mask["band_source"] == "teacher_adjusted":
        out["overall_band"] = mask["band"]
    return out


def mask_attempt_view(view: dict, record: ScoreRecord | None) -> dict:
    """Writing attempt view (assessment inside)."""
    if not view.get("assessment") or record is None:
        return view
    return {**view, "assessment": mask_assessment(view["assessment"], record)}


def mask_session_view(view: dict, record: ScoreRecord | None) -> dict:
    """Speaking session view (assessment inside)."""
    return mask_attempt_view(view, record)


def _blank_panel_result(result: dict) -> None:
    result["final_overall"] = None
    result["final_bands"] = None
    result["provisional"] = None
    result["disagreement"] = None
    moderator = result.get("moderator")
    if isinstance(moderator, dict):
        moderator["final_bands"] = None
        moderator["final_overall"] = None
        moderator["criteria"] = []
    for examiner in result.get("examiners") or []:
        examiner["overall_band"] = None
        examiner["criteria_bands"] = {}
        examiner["assessment"] = mask_assessment(
            examiner.get("assessment"), HIDDEN_RECORD) if examiner.get("assessment") else None


def mask_panel_view(view: dict, record: ScoreRecord | None) -> dict:
    """UC-07 run view (`result` is the PanelResult dump)."""
    result = view.get("result")
    if not result or record is None:
        return view
    mask = mask_band(record)
    out = copy.deepcopy(view)
    out["result"][REVIEW_KEY] = _review(mask)
    if mask["band"] is None:
        _blank_panel_result(out["result"])
    elif mask["band_source"] == "teacher_adjusted":
        out["result"]["final_overall"] = mask["band"]
    return out


BAND_KEYS = frozenset({"overall_band", "overall", "final_overall", "final_bands", "criteria",
                       "criteria_bands", "bands", "band"})


def _scrub(value):
    if isinstance(value, dict):
        return {k: (None if k in BAND_KEYS else _scrub(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    return value


def band_hidden(record: ScoreRecord | None) -> bool:
    return record is not None and mask_band(record)["band"] is None


def mask_trace_rows(rows: list[dict], record: ScoreRecord | None) -> list[dict]:
    """Trace/event rows for a learner: band values are blanked while the band is hidden
    (traces carry overall_band, compute_band arguments, panel_final...)."""
    return _scrub(rows) if band_hidden(record) else rows
