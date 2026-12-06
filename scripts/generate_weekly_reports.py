"""Run the UC-10 report workflow for every learner for the last completed ISO week (cron-able).

Idempotent per learner+week: a report that already exists is left as it is (a waiting one is
continued). Reports stop at the teacher gates: scores waiting for review -> awaiting_review;
otherwise ready for the teacher to publish. Nothing is sent to learners by this script.

  uv run python scripts/generate_weekly_reports.py [--week YYYY-MM-DD]
Suggestion wording uses the configured model, or the rule-based template when none is set."""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.auth.store import AuthStore  # noqa: E402
from agent.progress.store import ProgressStore  # noqa: E402
from agent.reports.service import ReportBusy, ReportService  # noqa: E402
from agent.reports.store import ReportStore  # noqa: E402
from agent.reports.weeks import last_completed_week, parse_week  # noqa: E402

ACTOR = "system:weekly-job"


def model_factory():
    from agent.config import Settings
    from agent.provider import UITModel

    return UITModel(Settings.load())  # ValueError when not configured -> template wording


def run(week_arg: str | None, service: ReportService, auth: AuthStore, now: float) -> dict:
    week = parse_week(week_arg, now) if week_arg else last_completed_week(now)
    counts: dict[str, int] = {}
    for learner in (u for u in auth.list_users() if u.role == "learner"):
        try:
            created, row = service.start(learner.user_id, week, ACTOR)
        except ReportBusy:
            status = "busy"
        else:
            status = row["status"] if created else f"existing:{row['status']}"
        counts[status] = counts.get(status, 0) + 1
        print(f"{learner.user_id}\t{week}\t{status}")
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--week", help="Any date inside the week (default: last completed week)")
    options = parser.parse_args()
    auth, progress, store = AuthStore(), ProgressStore(), ReportStore()
    service = ReportService(store, progress, auth, model_factory=model_factory)
    counts = run(options.week, service, auth, time.time())
    print("Summary:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "no learners")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
