import pytest

from agent.reports.review import ReviewError, review_score
from tests.reports_support import Env


@pytest.fixture()
def env(tmp_path):
    return Env(tmp_path)


def run(env, teacher, record_id, **kwargs):
    return review_score(env.progress, env.audit, env.auth, env.principal(teacher), record_id,
                        **kwargs)


def pending_id(env, learner):
    return env.progress.pending_for_learners([learner])[0].record_id


def test_adjust_writes_and_audits_old_and_new(env):
    rid = pending_id(env, "l-thuytien")
    out = run(env, "t-ha", rid, decision="adjust", teacher_band=6.0, note="Hạ điểm")
    assert out.old["visible_band"] is None and out.new["visible_band"] == 6.0
    entry = env.audit.query()[0]
    assert entry.action == "review_adjust" and entry.actor_id == "t-ha"
    assert entry.target_learner_id == "l-thuytien" and entry.old_value == out.old
    assert entry.new_value == out.new and entry.reason == "jump_vs_previous"
    assert "Hạ điểm" not in str(entry.model_dump())  # free text stays out of the audit log


@pytest.mark.parametrize("kwargs,status", [
    ({"decision": "adjust", "teacher_band": None, "note": "xx lý do"}, 400),
    ({"decision": "adjust", "teacher_band": 6.3, "note": "xx lý do"}, 400),
    ({"decision": "adjust", "teacher_band": 6.0}, 400),
    ({"decision": "reject"}, 400),
    ({"decision": "delete"}, 400),
])
def test_invalid_decisions(env, kwargs, status):
    rid = pending_id(env, "l-thuytien")
    with pytest.raises(ReviewError) as caught:
        run(env, "t-ha", rid, **kwargs)
    assert caught.value.status == status
    assert env.progress.get_record(rid).review_status == "pending"


def test_other_class_and_missing_records_answer_the_same(env):
    rid = pending_id(env, "l-ducthinh")
    with pytest.raises(ReviewError) as other:
        run(env, "t-ha", rid, decision="approve")
    with pytest.raises(ReviewError) as missing:
        run(env, "t-ha", "no-such-record", decision="approve")
    assert (other.value.status, str(other.value)) == (missing.value.status, str(missing.value))
    assert env.progress.get_record(rid).review_status == "pending"
    denied = env.audit.query()[0]
    assert denied.action == "access_denied" and denied.reason == "other_class"
    assert denied.target_learner_id == "l-ducthinh"


def test_learner_cannot_review_and_double_review_conflicts(env):
    rid = pending_id(env, "l-thuytien")
    with pytest.raises(ReviewError) as learner:
        run(env, "l-thuytien", rid, decision="approve")
    assert learner.value.status == 403
    run(env, "t-ha", rid, decision="approve")
    with pytest.raises(ReviewError) as again:
        run(env, "t-ha", rid, decision="reject", note="đã duyệt rồi")
    assert again.value.status == 409
