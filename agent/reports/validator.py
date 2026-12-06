"""Check a ProgressReport against the database (acceptance criteria 1 and 2 of UC-10).

Every number the report states is recomputed from the stored records and compared; every band
shown must carry a source label; a pending or rejected score must show no band."""

from collections import Counter
from datetime import date

from pydantic import BaseModel, Field

from agent.progress.models import BAND_SOURCE_LABELS, ESTIMATE_DISCLAIMER, SKILLS
from agent.progress.review_rules import band_source, visible_band
from agent.reports.collect import collect_week
from agent.reports.compose import ProgressReport, snapshot_hash
from agent.reports.weeks import mean_band, week_bounds

FORBIDDEN_KEYS = frozenset({"ai_band", "teacher_band", "reviewed_by"})


class Mismatch(BaseModel):
    field: str
    expected: object = None
    actual: object = None


class ValidationResult(BaseModel):
    mismatches: list[Mismatch] = Field(default_factory=list)
    numbers_checked: int = 0
    bands_shown: int = 0
    bands_labelled: int = 0

    @property
    def ok(self) -> bool:
        return not self.mismatches

    @property
    def label_coverage(self) -> float:
        return 1.0 if not self.bands_shown else self.bands_labelled / self.bands_shown


class _Checker:
    def __init__(self):
        self.result = ValidationResult()

    def eq(self, name, expected, actual):
        self.result.numbers_checked += 1
        if expected != actual:
            self.result.mismatches.append(Mismatch(field=name, expected=expected, actual=actual))


def _leaks(value, path="") -> list[str]:
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in FORBIDDEN_KEYS:
                found.append(f"{path}/{key}")
            found += _leaks(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found += _leaks(item, f"{path}/{index}")
    return found


def validate_report(report: ProgressReport | dict, progress, *,
                    catalog: dict | None = None) -> ValidationResult:
    """Recompute everything from `progress`; returns the mismatches and coverage counters."""
    raw = report if isinstance(report, dict) else report.model_dump(mode="json")
    if isinstance(report, dict):
        report = ProgressReport.model_validate(report)
    check = _Checker()
    week_start = date.fromisoformat(report.week_start)
    fresh = collect_week(progress, report.learner_id, week_start, catalog=catalog,
                         weeks_back=len(next(iter(report.timeline.values()), [])) - 1)
    start, end = week_bounds(week_start)
    records = [r for r in progress.list_records(report.learner_id, until=end)
               if r.created_at < end]
    empty = report.status == "empty_week"

    # timeline: re-bucket the raw records here, independently of collect_week
    for skill in SKILLS:
        points = report.timeline.get(skill, [])
        for point in points:
            monday = date.fromisoformat(point.week_start)
            lo, hi = week_bounds(monday)
            rows = [r for r in records if r.skill == skill and lo <= r.created_at < hi]
            bands = [visible_band(r) for r in rows if visible_band(r) is not None]
            tag = f"timeline.{skill}.{point.week_start}"
            check.eq(f"{tag}.band", mean_band(bands), point.band)
            check.eq(f"{tag}.n", len(bands), point.n)
            check.eq(f"{tag}.n_pending", sum(r.review_status == "pending" for r in rows),
                     point.n_pending)
            check.eq(f"{tag}.sources",
                     dict(sorted(Counter(band_source(r) for r in rows
                                         if visible_band(r) is not None).items())),
                     point.sources)
            if point.band is not None:
                check.result.bands_shown += 1
                labelled = point.n > 0 and sum(point.sources.values()) == point.n and all(
                    key in BAND_SOURCE_LABELS for key in point.sources)
                check.result.bands_labelled += int(labelled)

    # this week's scores: one by one against the stored record
    week_ids = {r.record_id for r in records if start <= r.created_at}
    check.eq("this_week.record_ids", sorted(week_ids),
             sorted(x.record_id for x in report.this_week))
    for line in report.this_week:
        try:
            record = progress.get_record(line.record_id)
        except LookupError:
            check.eq(f"this_week.{line.record_id}", "missing record", "in report")
            continue
        tag = f"this_week.{line.record_id}"
        source = band_source(record)
        check.eq(f"{tag}.learner", report.learner_id, record.learner_id)
        check.eq(f"{tag}.visible_band", visible_band(record), line.visible_band)
        check.eq(f"{tag}.band_source", source, line.band_source)
        check.eq(f"{tag}.label", BAND_SOURCE_LABELS[source], line.label)
        if line.visible_band is not None:
            check.result.bands_shown += 1
            check.result.bands_labelled += int(
                line.band_source in BAND_SOURCE_LABELS
                and line.label == BAND_SOURCE_LABELS[line.band_source])
        if line.review_status in ("pending", "rejected"):
            check.eq(f"{tag}.hidden_band", None, line.visible_band)

    check.eq("pending_count", sum(r.review_status == "pending" for r in records
                                  if start <= r.created_at), report.pending_count)
    check.eq("rejected_count", sum(r.review_status == "rejected" for r in records
                                   if start <= r.created_at), report.rejected_count)
    check.eq("weaknesses", [(w.code, w.count) for w in fresh.weaknesses],
             [(w.code, w.count) for w in report.weaknesses])
    check.eq("plan_completion",
             None if empty else (fresh.plan_completion.model_dump()
                                 if fresh.plan_completion else None),
             report.plan_completion.model_dump() if report.plan_completion else None)
    check.eq("overall", fresh.overall, report.overall)
    check.eq("overall_inputs", fresh.overall_inputs, report.overall_inputs)
    if report.overall is not None:
        check.result.bands_shown += 1
        check.result.bands_labelled += int(report.disclaimer == ESTIMATE_DISCLAIMER)
    check.eq("disclaimer", ESTIMATE_DISCLAIMER, report.disclaimer)
    check.eq("data_snapshot_hash", snapshot_hash(fresh), report.data_snapshot_hash)
    check.eq("learner_visible_leaks", [], _leaks(raw))
    return check.result
