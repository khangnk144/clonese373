"""Aggregate one learner's week from the ProgressStore. Pure code: every number in a report is
computed here (or re-computed by the validator), never by a model."""

import json
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from agent.config import ROOT
from agent.progress.models import BAND_SOURCE_LABELS, SKILLS
from agent.progress.review_rules import band_source, visible_band
from agent.reports.weeks import WEEK, mean_band, percent, week_bounds, week_start_ts

HISTORY_PATH = ROOT / "data" / "demo" / "history.json"
PLAN_ORDER = (("writing", "Bài Writing"), ("speaking", "Bài Speaking"),
              ("reading", "Bài Reading"), ("listening", "Bài Listening"),
              ("vocab_reviews", "Lượt ôn từ vựng"))
TOP_WEAKNESSES = 3
WEAKNESS_WEEKS = 4


class TimelinePoint(BaseModel):
    week_start: str
    band: float | None = None  # None = gap: no visible band that week (never interpolated)
    n: int = 0  # visible bands averaged
    n_pending: int = 0  # records of that week still waiting for the teacher
    sources: dict[str, int] = Field(default_factory=dict)  # band_source -> bands averaged


class RecordLine(BaseModel):
    """What a report says about one score. No AI band here unless it is the visible band."""

    record_id: str
    skill: str
    uc: str
    task: str | None = None
    created_at: float
    visible_band: float | None = None
    band_source: str
    label: str
    review_status: str
    teacher_note: str | None = None


class PendingLine(BaseModel):
    record_id: str
    skill: str
    reason: str | None = None


class WeaknessItem(BaseModel):
    code: str
    description: str
    count: int


class PlanItem(BaseModel):
    key: str
    label: str
    done: int
    target: int
    percent: int | None = None


class PlanCompletion(BaseModel):
    items: list[PlanItem]
    overall_percent: int | None = None


class WeekData(BaseModel):
    learner_id: str
    week_start: str
    week_end: str
    timeline: dict[str, list[TimelinePoint]]
    this_week: list[RecordLine] = Field(default_factory=list)
    pending: list[PendingLine] = Field(default_factory=list)
    pending_count: int = 0
    rejected_count: int = 0
    weaknesses: list[WeaknessItem] = Field(default_factory=list)
    plan_completion: PlanCompletion | None = None
    overall: float | None = None
    overall_inputs: dict[str, float] = Field(default_factory=dict)
    activity_total: int = 0
    has_data: bool = False


@lru_cache(maxsize=4)
def _catalog_from(path: str) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    catalog = data.get("weakness_catalog") if isinstance(data, dict) else None
    return catalog if isinstance(catalog, dict) else {}


def load_catalog(path: Path | None = None) -> dict:
    """Weakness code -> Vietnamese description (data/demo/history.json); {} when absent."""
    return dict(_catalog_from(str(path or HISTORY_PATH)))


def record_line(record) -> RecordLine:
    source = band_source(record)
    shown = record.review_status in ("adjusted", "rejected")
    return RecordLine(
        record_id=record.record_id, skill=record.skill, uc=record.uc, task=record.task,
        created_at=record.created_at, visible_band=visible_band(record), band_source=source,
        label=BAND_SOURCE_LABELS[source], review_status=record.review_status,
        teacher_note=record.teacher_note if shown else None)


def _in_week(record, week_start: date) -> bool:
    start, end = week_bounds(week_start)
    return start <= record.created_at < end


def collect_week(progress, learner_id: str, week_start: date, *, weeks_back: int = 8,
                 catalog: dict | None = None) -> WeekData:
    catalog = load_catalog() if catalog is None else catalog
    start, end = week_bounds(week_start)
    records = [r for r in progress.list_records(learner_id, until=end) if r.created_at < end]
    mine = [r for r in records if _in_week(r, week_start)]

    timeline = {}
    for skill in SKILLS:
        points = []
        for back in range(weeks_back, -1, -1):
            monday = week_start - back * WEEK
            week_records = [r for r in records if r.skill == skill and _in_week(r, monday)]
            shown = [r for r in week_records if visible_band(r) is not None]
            bands = [visible_band(r) for r in shown]
            points.append(TimelinePoint(
                week_start=monday.isoformat(), band=mean_band(bands), n=len(bands),
                n_pending=sum(r.review_status == "pending" for r in week_records),
                sources=dict(sorted(Counter(band_source(r) for r in shown).items()))))
        timeline[skill] = points

    pending = [PendingLine(record_id=r.record_id, skill=r.skill, reason=r.review_reason)
               for r in mine if r.review_status == "pending"]

    since_weaknesses = week_start_ts(week_start - (WEAKNESS_WEEKS - 1) * WEEK)
    counter = Counter(code for r in records
                      if r.created_at >= since_weaknesses and visible_band(r) is not None
                      for code in r.weaknesses)
    top = sorted(counter.items(), key=lambda item: (-item[1], item[0]))[:TOP_WEAKNESSES]
    weaknesses = [WeaknessItem(code=code, description=catalog.get(code, code), count=count)
                  for code, count in top]

    activities = [a for a in progress.activities(learner_id, since=start, until=end)
                  if start <= a.at < end]
    plan = _plan(progress, learner_id, mine, activities)

    latest = {}
    for record in records:  # oldest first, so the last visible one wins
        band = visible_band(record)
        if band is not None:
            latest[record.skill] = band
    overall = mean_band(latest.values()) if len(latest) == len(SKILLS) else None

    return WeekData(
        learner_id=learner_id, week_start=week_start.isoformat(),
        week_end=(week_start + timedelta(days=6)).isoformat(), timeline=timeline,
        this_week=[record_line(r) for r in mine], pending=pending,
        pending_count=len(pending),
        rejected_count=sum(r.review_status == "rejected" for r in mine), weaknesses=weaknesses,
        plan_completion=plan, overall=overall,
        overall_inputs=dict(sorted(latest.items())) if overall is not None else {},
        activity_total=sum(a.count for a in activities), has_data=bool(mine or activities))


def _plan(progress, learner_id, mine, activities) -> PlanCompletion | None:
    targets = progress.get_weekly_targets(learner_id)
    if not targets:
        return None
    done = {skill: sum(1 for r in mine if r.skill == skill and r.review_status != "rejected")
            for skill in SKILLS}
    done["vocab_reviews"] = sum(a.count for a in activities if a.kind == "vocab_review")
    items = [PlanItem(key=key, label=label, done=done[key], target=int(targets[key]),
                      percent=percent(done[key], int(targets[key])))
             for key, label in PLAN_ORDER if key in targets]
    if not items:
        return None
    total = sum(item.target for item in items)
    capped = sum(min(item.done, item.target) for item in items)
    return PlanCompletion(items=items, overall_percent=percent(capped, total))
