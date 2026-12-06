"""Node bodies, routing and report storage without langgraph: a tiny driver walks the same
routing functions the graph uses (the graph itself is tested in test_reports_graph.py)."""

import pytest

from agent.reports import nodes
from agent.reports.compose import compose_report
from agent.reports.store import ReportNotFound, ReportStore
from agent.trace import Trace
from tests.reports_support import NOW, WEEK, Env

ROUTES = {
    "check_reviews": nodes.after_check, "review_gate": nodes.after_review_gate,
    "compose": nodes.after_compose, "validate": nodes.after_validate,
    "publish_gate": nodes.after_publish_gate,
    "publish": lambda s: {"end": "END"}.get(nodes.after_publish(s), nodes.after_publish(s)),
}
EDGES = {"collect": "check_reviews", "finish_empty": "END", "fail": "END"}


class Driver:
    """Runs nodes like the graph: gates stop the walk and are resumed with an action."""

    def __init__(self, env: Env, learner: str, compose=compose_report):
        self.env = env
        self.ctx = nodes.ReportContext(
            trace=Trace(env.tmp_path / "traces", run_id="run1"), clock=lambda: NOW,
            progress=env.progress, store=env.reports, auth=env.auth, compose=compose)
        klass = env.auth.class_of(learner)
        env.reports.create("r1", learner, klass.class_id, WEEK.isoformat(), "run1")
        self.state = nodes.initial_state("r1", "run1", learner, klass.class_id,
                                         WEEK.isoformat(), "t-test")
        self.visited: list[str] = []
        self.at = "collect"

    def run(self) -> str:
        """Walk until a gate or the end; returns the node waiting (or END)."""
        while self.at not in ("END", "review_gate", "publish_gate"):
            self.step()
        if self.at in ("review_gate", "publish_gate"):
            opener = (nodes.review_gate_open if self.at == "review_gate"
                      else nodes.publish_gate_open)
            opener(self.state, self.ctx)
        return self.at

    def step(self):
        update = nodes.NODES[self.at](self.state, self.ctx)
        self.visited.append(self.at)
        self.state = {**self.state, **update}
        self.at = ROUTES[self.at](self.state) if self.at in ROUTES else EDGES[self.at]

    def resume(self, action: dict) -> str:
        gate = self.at
        resumed = (nodes.review_gate_resumed if gate == "review_gate"
                   else nodes.publish_gate_resumed)
        self.state = {**self.state, **resumed(self.state, self.ctx, action)}
        self.visited.append(gate)
        self.at = ROUTES[gate](self.state)
        return self.run()


@pytest.fixture()
def env(tmp_path):
    return Env(tmp_path)


def test_normal_week_runs_to_the_publish_gate(env):
    driver = Driver(env, "l-minhanh")
    assert driver.run() == "publish_gate"
    assert driver.visited == ["collect", "check_reviews", "compose", "validate"]
    row = env.reports.get("r1")
    assert row["status"] == "ready" and row["payload"]["status"] == "ready"
    assert driver.state["validation"]["ok"]
    assert driver.resume({"type": "publish", "actor_id": "t-ha"}) == "END"
    row = env.reports.get("r1")
    assert row["status"] == "published" and row["published_by"] == "t-ha"
    assert row["payload"]["status"] == "published" and row["published_at"] == NOW


def test_pending_week_waits_then_resumes_without_rerunning_earlier_nodes(env):
    driver = Driver(env, "l-ducthinh")
    assert driver.run() == "review_gate"
    assert env.reports.get("r1")["status"] == "awaiting_review"
    assert driver.visited == ["collect", "check_reviews"]
    # resuming while the score is still pending keeps waiting (nothing is composed)
    assert driver.resume({"type": "reviewed"}) == "review_gate"
    assert "compose" not in driver.visited
    pending = env.progress.pending_for_learners(["l-ducthinh"])[0]
    env.progress.apply_review(pending.record_id, decision="adjust", reviewer_id="t-lan",
                              teacher_band=4.0, note="Hạ điểm vì lạc ý")
    assert driver.resume({"type": "reviewed"}) == "publish_gate"
    assert driver.visited.count("collect") == 1 and driver.visited.count("compose") == 1
    payload = env.reports.get("r1")["payload"]
    line = next(x for x in payload["this_week"] if x["record_id"] == pending.record_id)
    assert line["visible_band"] == 4.0 and line["band_source"] == "teacher_adjusted"
    assert payload["pending_count"] == 0


def test_rejected_score_shows_no_band(env):
    driver = Driver(env, "l-ducthinh")
    driver.run()
    pending = env.progress.pending_for_learners(["l-ducthinh"])[0]
    env.progress.apply_review(pending.record_id, decision="reject", reviewer_id="t-lan",
                              note="Không công nhận")
    assert driver.resume({"type": "reviewed"}) == "publish_gate"
    payload = env.reports.get("r1")["payload"]
    line = next(x for x in payload["this_week"] if x["record_id"] == pending.record_id)
    assert line["visible_band"] is None and line["band_source"] == "rejected"
    assert payload["rejected_count"] == 1 and line["teacher_note"] == "Không công nhận"


def test_publish_is_refused_when_a_new_pending_score_appears(env):
    driver = Driver(env, "l-minhanh")
    assert driver.run() == "publish_gate"
    env.progress.record_score(learner_id="l-minhanh", skill="writing", uc="uc02",
                              attempt_ref="late", ai_band=8.5, created_at=NOW - 60)
    assert driver.resume({"type": "publish", "actor_id": "t-ha"}) == "review_gate"
    assert driver.state["refusal"] == "pending_review"
    assert env.reports.get("r1")["status"] == "awaiting_review"


def test_empty_week_ends_without_compose_or_gate(env):
    driver = Driver(env, "l-hoangnam")
    assert driver.run() == "END"
    assert driver.visited == ["collect", "check_reviews", "finish_empty"]
    row = env.reports.get("r1")
    assert row["status"] == "empty_week" and row["payload"]["plan_completion"] is None


def test_validation_failure_recomposes_twice_then_fails(env):
    def corrupt(data, **kwargs):
        report, meta = compose_report(data, **kwargs)
        report.overall = 1.0 if report.overall != 1.0 else 2.0
        return report, meta

    driver = Driver(env, "l-minhanh", compose=corrupt)
    assert driver.run() == "END"
    assert driver.visited.count("compose") == 3 and driver.visited[-1] == "fail"
    row = env.reports.get("r1")
    assert row["status"] == "failed" and "overall" in row["info"]["mismatches"]


def test_validation_failure_then_success_reaches_the_gate(env):
    calls = []

    def flaky(data, **kwargs):
        report, meta = compose_report(data, **kwargs)
        calls.append(1)
        if len(calls) == 1:
            report.pending_count = 9
        return report, meta

    driver = Driver(env, "l-minhanh", compose=flaky)
    assert driver.run() == "publish_gate"
    assert driver.visited.count("compose") == 2 and env.reports.get("r1")["status"] == "ready"


def test_store_basics_and_retention(tmp_path):
    clock = [NOW]
    store = ReportStore(tmp_path / "r.sqlite3", clock=lambda: clock[0])
    store.create("a", "l-1", "c", "2026-11-16", "run")
    store.create("b", "l-1", "c", "2026-11-23", "run2")
    with pytest.raises(Exception):  # one report per learner and week
        store.create("c", "l-1", "c", "2026-11-23", "run3")
    assert store.find("l-1", "2026-11-23")["report_id"] == "b"
    store.set_status("a", "ready", payload={"x": 1})
    assert store.mark_published("a", "t-1")["status"] == "published"
    with pytest.raises(ValueError):
        store.mark_published("b", "t-1")  # not ready
    assert [r["report_id"] for r in store.list_for_learner("l-1")] == ["b", "a"]
    assert [r["report_id"] for r in store.list_for_learner("l-1", published_only=True)] == ["a"]
    with pytest.raises(ValueError):
        store.set_status("a", "bogus")
    with pytest.raises(ReportNotFound):
        store.get("zzz")
    clock[0] += 400 * 86400
    assert ReportStore(tmp_path / "r.sqlite3", clock=lambda: clock[0]).list_for_learner(
        "l-1") == []


def test_delete_learner_removes_reports(tmp_path):
    store = ReportStore(tmp_path / "r.sqlite3")
    store.create("a", "l-1", None, "2026-11-16", "run")
    store.create("b", "l-2", None, "2026-11-16", "run")
    assert store.delete_learner("l-1") == 1 and store.ids_for("l-2") == ["b"]
