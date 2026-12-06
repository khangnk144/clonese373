"""Week arithmetic and number rounding for reports. Pure code, stdlib only.

A report week runs Monday 00:00 to the next Monday 00:00 in Vietnam time (UTC+7), so the same
instant always falls in the same week on every machine."""

from datetime import date, datetime, timedelta, timezone

REPORT_TZ = timezone(timedelta(hours=7))
WEEK = timedelta(days=7)


def parse_week(value: str | date | None, now: float) -> date:
    """The Monday of the week named by `value` (YYYY-MM-DD); None means the week of `now`."""
    if value is None or value == "":
        day = datetime.fromtimestamp(now, REPORT_TZ).date()
    elif isinstance(value, datetime):
        day = value.date()
    elif isinstance(value, date):
        day = value
    else:
        try:
            day = date.fromisoformat(str(value))
        except ValueError:
            raise ValueError("Tuần phải có dạng YYYY-MM-DD.") from None
    return day - timedelta(days=day.weekday())


def week_start_ts(week_start: date) -> float:
    return datetime(week_start.year, week_start.month, week_start.day,
                    tzinfo=REPORT_TZ).timestamp()


def week_bounds(week_start: date) -> tuple[float, float]:
    """[start, end): `end` is the first instant of the next week."""
    return week_start_ts(week_start), week_start_ts(week_start + WEEK)


def week_of(ts: float) -> date:
    return parse_week(None, ts)


def last_completed_week(now: float) -> date:
    return parse_week(None, now) - WEEK


def round_band(total_half_bands: int, count: int) -> float | None:
    """IELTS-style mean: nearest 0.5, ties (.25, .75) up. `total_half_bands` is the sum of
    bands expressed in half-band units, so the arithmetic is exact (no float drift)."""
    if count <= 0:
        return None
    return ((2 * total_half_bands + count) // (2 * count)) / 2


def mean_band(bands) -> float | None:
    bands = list(bands)
    return round_band(sum(int(round(b * 2)) for b in bands), len(bands))


def percent(done: int, target: int) -> int | None:
    """Completion percent capped at 100, rounded half up; None when there is no target."""
    if target <= 0:
        return None
    return (200 * min(done, target) + target) // (2 * target)
