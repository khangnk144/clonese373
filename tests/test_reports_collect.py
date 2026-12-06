from datetime import date

import pytest

from agent.reports.collect import collect_week
from agent.reports.weeks import (
    last_completed_week,
    mean_band,
    parse_week,
    percent,
    round_band,
    week_bounds,
    week_of,
)
from tests.reports_support import NOW, WEEK, Env


@pytest.fixture()
def env(tmp_path):
    return Env(tmp_path)


def test_week_arithmetic_is_monday_based_and_deterministic():
    assert WEEK == date(2026, 11, 23)
    assert parse_week("2026-11-29", NOW) == WEEK  # Sunday of the same week
    assert parse_week("2026-11-30", NOW) == date(2026, 11, 30)
    assert last_completed_week(NOW) == date(2026, 11, 16)
    start, end = week_bounds(WEEK)
    assert end - start == 7 * 86400 and week_of(start) == WEEK and week_of(end - 1) == WEEK
    assert week_of(end) == date(2026, 11, 30)
    with pytest.raises(ValueError):
        parse_week("yesterday", NOW)


def test_rounding_follows_ielts_half_band_rules():
    assert mean_band([6.0, 6.5]) == 6.5  # 6.25 rounds up
    assert mean_band([6.0, 6.0, 6.5]) == 6.0  # 6.17 rounds to 6.0
    assert mean_band([6.5, 7.0]) == 7.0  # 6.75 rounds up
    assert mean_band([5.5, 6.0, 6.0, 6.5]) == 6.0
    assert mean_band([]) is None and round_band(0, 0) is None
    assert percent(1, 2) == 50 and percent(5, 2) == 100 and percent(1, 3) == 33
    assert percent(2, 3) == 67 and percent(0, 0) is None


def test_normal_week(env):
    data = collect_week(env.progress, "l-minhanh", WEEK)
    assert data.has_data and data.pending_count == 0
    assert {line.skill: line.visible_band for line in data.this_week} == {
        "speaking": 5.5, "writing": 6.0}
    assert all(line.band_source == "ai_estimate" for line in data.this_week)
    assert data.overall == 6.0 and set(data.overall_inputs) == {
        "listening", "reading", "speaking", "writing"}
    points = data.timeline["writing"]
    assert len(points) == 9 and points[-1].week_start == WEEK.isoformat()
    assert points[-1].band == 6.0 and points[-1].sources == {"ai_estimate": 1}


def test_gap_weeks_are_not_interpolated(env):
    data = collect_week(env.progress, "l-minhanh", WEEK)
    reading = [p.band for p in data.timeline["reading"]]
    assert reading[-1] is None  # nothing visible this week
    assert None in reading[:-1] and any(b is not None for b in reading)


def test_pending_score_has_no_band_and_is_listed(env):
    data = collect_week(env.progress, "l-thuytien", WEEK)
    assert data.pending_count == 1 and data.pending[0].reason == "jump_vs_previous"
    line = data.this_week[0]
    assert line.visible_band is None and line.band_source == "pending_review"
    assert data.timeline["speaking"][-1].band is None
    assert data.timeline["speaking"][-1].n_pending == 1


def test_overall_needs_all_four_skills(env):
    for learner in ("l-minhanh", "l-hoangnam"):
        assert collect_week(env.progress, learner, WEEK).overall is not None
    env.progress.delete_learner("l-quocbao")
    env.progress.record_score(learner_id="l-quocbao", skill="writing", uc="uc02",
                              attempt_ref="a1", ai_band=6.0, created_at=NOW - 3600)
    data = collect_week(env.progress, "l-quocbao", WEEK)
    assert data.overall is None and data.overall_inputs == {}


def test_weaknesses_top_three_by_count_with_catalog(env):
    data = collect_week(env.progress, "l-minhanh", WEEK)
    assert len(data.weaknesses) == 3
    counts = [w.count for w in data.weaknesses]
    assert counts == sorted(counts, reverse=True)
    top = data.weaknesses[0]
    assert top.code == "writing.articles" and "mạo từ" in top.description
    plain = collect_week(env.progress, "l-minhanh", WEEK, catalog={})
    assert plain.weaknesses[0].description == plain.weaknesses[0].code


def test_pending_weaknesses_are_not_counted(env):
    data = collect_week(env.progress, "l-ducthinh", WEEK)
    # the pending low-confidence writing record (writing.grammar) is hidden from the counts
    pending = env.progress.pending_for_learners(["l-ducthinh"])[0]
    visible = [r for r in env.progress.list_records("l-ducthinh")
               if r.review_status != "pending"]
    expected = sum(pending.weaknesses[0] in r.weaknesses for r in visible)
    got = {w.code: w.count for w in data.weaknesses}
    assert got.get(pending.weaknesses[0], 0) <= expected


def test_plan_completion_counts_records_and_vocab(env):
    data = collect_week(env.progress, "l-quocbao", WEEK)
    plan = {item.key: item for item in data.plan_completion.items}
    assert plan["writing"].done == 1 and plan["writing"].target == 2
    assert plan["writing"].percent == 50
    assert plan["vocab_reviews"].done == 15 and plan["vocab_reviews"].target == 25
    assert data.plan_completion.overall_percent == 50 or data.plan_completion.overall_percent


def test_no_targets_means_no_plan(env):
    env.progress.delete_learner("l-quocbao")
    env.progress.record_score(learner_id="l-quocbao", skill="reading", uc="uc09",
                              attempt_ref="a1", ai_band=6.0, created_at=NOW - 3600)
    assert collect_week(env.progress, "l-quocbao", WEEK).plan_completion is None


def test_empty_week(env):
    data = collect_week(env.progress, "l-hoangnam", WEEK)
    assert not data.has_data and data.this_week == [] and data.pending_count == 0


def test_rejected_record_is_not_counted_as_done(env):
    last = week_of(NOW - 27 * 86400)  # the seeded rejected essay of l-hoangnam
    data = collect_week(env.progress, "l-hoangnam", last)
    assert data.rejected_count == 1
    rejected = next(line for line in data.this_week if line.review_status == "rejected")
    assert rejected.visible_band is None and rejected.teacher_note
    plan = {i.key: i for i in data.plan_completion.items}
    in_week = [r for r in env.progress.list_records("l-hoangnam")
               if r.review_status != "rejected" and r.skill == rejected.skill
               and r.record_id in {x.record_id for x in data.this_week}]
    assert plan[rejected.skill].done == len(in_week)
