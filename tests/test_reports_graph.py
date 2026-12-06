"""The LangGraph workflow and ReportService (needs langgraph; skipped where it is missing)."""

import json
from collections import Counter

import pytest

pytest.importorskip("langgraph")

from agent.reports.service import PublishRefused, ReportService  # noqa: E402
from tests.reports_support import NOW, WEEK, Env  # noqa: E402


@pytest.fixture()
def env(tmp_path):
    return Env(tmp_path)


@pytest.fixture()
def service(env):
    return ReportService(env.reports, env.progress, env.auth, clock=env.now,
                         trace_dir=env.tmp_path / "traces")


def node_counts(service, row) -> Counter:
    path = service.trace_dir / f"{row['run_id']}.jsonl"
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return Counter(e["node"] for e in events if e["event"] == "node_completed")


def test_normal_week_then_publish(env, service):
    created, row = service.start("l-minhanh", WEEK, "t-ha")
    assert created and row["status"] == "ready"
    assert service.paused_at(row["report_id"]) == "publish_gate"
    published = service.publish(row["report_id"], "t-ha")
    assert published["status"] == "published" and published["published_by"] == "t-ha"
    counts = node_counts(service, row)
    assert counts == Counter(collect=1, check_reviews=1, compose=1, validate=1,
                             publish_gate=1, publish=1)


def test_start_is_idempotent_per_learner_and_week(env, service):
    _, first = service.start("l-minhanh", WEEK, "t-ha")
    created, again = service.start("l-minhanh", WEEK, "t-ha")
    assert not created and again["report_id"] == first["report_id"]
    assert env.reports.list_for_learner("l-minhanh") == [again]


def test_pending_report_resumes_after_the_teacher_decision(env, service):
    _, row = service.start("l-thuytien", WEEK, "t-ha")
    assert row["status"] == "awaiting_review" and row["payload"] is None
    with pytest.raises(PublishRefused) as refused:
        service.publish(row["report_id"], "t-ha")
    assert refused.value.code == "pending_review"
    assert service.resume_learner("l-thuytien") == [row["report_id"]]  # still pending: waits
    assert env.reports.get(row["report_id"])["status"] == "awaiting_review"
    record = env.progress.pending_for_learners(["l-thuytien"])[0]
    env.progress.apply_review(record.record_id, decision="adjust", reviewer_id="t-ha",
                              teacher_band=6.0, note="Hạ điểm")
    assert service.resume_learner("l-thuytien") == [row["report_id"]]
    after = env.reports.get(row["report_id"])
    assert after["status"] == "ready"
    line = next(x for x in after["payload"]["this_week"] if x["record_id"] == record.record_id)
    assert line["visible_band"] == 6.0 and line["band_source"] == "teacher_adjusted"
    counts = node_counts(service, row)
    assert counts["collect"] == 1 and counts["check_reviews"] == 1 and counts["compose"] == 1
    assert counts["review_gate"] == 2  # one wasted resume (still pending) and the real one
    assert service.resume_learner("l-thuytien") == []  # nothing waits any more
    assert service.publish(row["report_id"], "t-ha")["status"] == "published"


def test_rejection_flows_to_the_report(env, service):
    _, row = service.start("l-ducthinh", WEEK, "t-lan")
    record = env.progress.pending_for_learners(["l-ducthinh"])[0]
    env.progress.apply_review(record.record_id, decision="reject", reviewer_id="t-lan",
                              note="Không công nhận điểm này")
    service.resume_learner("l-ducthinh")
    payload = env.reports.get(row["report_id"])["payload"]
    assert payload["rejected_count"] == 1
    line = next(x for x in payload["this_week"] if x["record_id"] == record.record_id)
    assert line["visible_band"] is None and line["band_source"] == "rejected"


def test_publish_with_a_new_pending_score_is_refused_and_waits(env, service):
    _, row = service.start("l-minhanh", WEEK, "t-ha")
    env.progress.record_score(learner_id="l-minhanh", skill="speaking", uc="uc03",
                              attempt_ref="late", ai_band=9.0, created_at=NOW - 60)
    with pytest.raises(PublishRefused) as refused:
        service.publish(row["report_id"], "t-ha")
    assert refused.value.code == "pending_review"
    assert env.reports.get(row["report_id"])["status"] == "awaiting_review"
    assert service.paused_at(row["report_id"]) == "review_gate"


def test_empty_week_and_restart_when_data_arrives(env, service):
    _, row = service.start("l-hoangnam", WEEK, "t-lan")
    assert row["status"] == "empty_week"
    assert node_counts(service, row) == Counter(collect=1, check_reviews=1, finish_empty=1)
    env.progress.record_score(learner_id="l-hoangnam", skill="reading", uc="uc09",
                              attempt_ref="new", ai_band=6.0, created_at=NOW - 60)
    created, again = service.start("l-hoangnam", WEEK, "t-lan")
    assert created and again["status"] == "ready"


def test_validation_failure_ends_failed(env):
    from agent.reports.compose import compose_report

    def corrupt(data, **kwargs):
        report, meta = compose_report(data, **kwargs)
        report.pending_count = 99
        return report, meta

    service = ReportService(env.reports, env.progress, env.auth, clock=env.now,
                            trace_dir=env.tmp_path / "traces", compose_fn=corrupt)
    _, row = service.start("l-minhanh", WEEK, "t-ha")
    assert row["status"] == "failed" and node_counts(service, row)["compose"] == 3
    with pytest.raises(PublishRefused):
        service.publish(row["report_id"], "t-ha")


def test_crash_marks_the_report_failed(env):
    def boom(data, **kwargs):
        raise RuntimeError("disk full")

    service = ReportService(env.reports, env.progress, env.auth, clock=env.now,
                            trace_dir=env.tmp_path / "traces", compose_fn=boom)
    with pytest.raises(RuntimeError):
        service.start("l-minhanh", WEEK, "t-ha")
    assert env.reports.find("l-minhanh", WEEK.isoformat())["status"] == "failed"
