from agent.audit import AuditLog


def make(tmp_path):
    return AuditLog(tmp_path / "audit.sqlite3", clock=iter(range(1, 1000)).__next__)


def test_record_and_query_newest_first(tmp_path):
    log = make(tmp_path)
    log.record(actor_id="t-ha", actor_role="teacher", action="review_adjust",
               target_learner_id="l-minhanh", resource_kind="score_record", resource_id="r1",
               old_value={"band": 6.5}, new_value={"band": 6.0}, reason="jump")
    log.record(actor_id="l-minhanh", actor_role="learner", action="login")
    entries = log.query()
    assert [e.action for e in entries] == ["login", "review_adjust"]
    assert entries[1].old_value == {"band": 6.5} and entries[1].outcome == "allowed"
    assert [e.action for e in log.query(actor_id="t-ha")] == ["review_adjust"]
    assert [e.action for e in log.query(target_learner_ids=["l-minhanh"])] == ["review_adjust"]
    assert log.query(target_learner_ids=[]) == []
    assert len(log.query(limit=1)) == 1


def test_denied_outcome(tmp_path):
    log = make(tmp_path)
    log.record(actor_id="l-a", actor_role="learner", action="access_denied", outcome="denied",
               resource_kind="writing_attempt", resource_id="w1", target_learner_id="l-b")
    entry = log.query()[0]
    assert entry.outcome == "denied" and entry.target_learner_id == "l-b"


def test_delete_learner_entries_leaves_tombstone(tmp_path):
    log = make(tmp_path)
    log.record(actor_id="l-a", actor_role="learner", action="login")
    log.record(actor_id="t-ha", actor_role="teacher", action="view_report",
               target_learner_id="l-a")
    log.record(actor_id="t-ha", actor_role="teacher", action="view_report",
               target_learner_id="l-b")
    assert log.delete_learner_entries("l-a") == 2
    rows = log.query()
    assert [(e.action, e.actor_id) for e in rows] == [("delete_data", "l-a"),
                                                       ("view_report", "t-ha")]
    assert rows[0].new_value == {"audit_entries_removed": 2}
    assert log.delete_learner_entries("l-a") == 0  # the tombstone survives a second delete
    assert [e.action for e in log.query(actor_id="l-a")] == ["delete_data", "delete_data"]
