"""UC-10 HTTP contract: roles, scoping (404 for other classes), review -> resume -> publish,
learner visibility and audit. Needs fastapi and langgraph (run with `uv run pytest`)."""

import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from agent.progress.models import ESTIMATE_DISCLAIMER  # noqa: E402
from tests.report_api_support import ApiEnv  # noqa: E402
from tests.reports_support import WEEK  # noqa: E402

WEEK_ISO = WEEK.isoformat()


@pytest.fixture()
def env(tmp_path):
    return ApiEnv(tmp_path)


def start(client, learner, week=WEEK_ISO):
    return client.post(f"/api/teacher/learners/{learner}/reports", json={"week": week})


def denied(env):
    return [e for e in env.audit.query() if e.action == "access_denied"]


# ---- roles ------------------------------------------------------------------------------
def test_login_is_required_and_roles_are_separated(env):
    anon = env.client()
    for method, path in (("get", "/api/teacher/classes"), ("get", "/api/teacher/reviews"),
                         ("get", "/api/me/reports"), ("get", "/api/teacher/audit")):
        assert getattr(anon, method)(path).status_code == 401
    learner = env.client("minhanh")
    for path in ("/api/teacher/classes", "/api/teacher/reviews", "/api/teacher/audit"):
        assert learner.get(path).status_code == 403
    assert learner.post("/api/teacher/assistant", json={"question": "x"}).status_code == 403
    teacher = env.client("co.ha")
    assert teacher.get("/api/me/reports").status_code == 403
    assert teacher.post("/api/me/assistant", json={"question": "x"}).status_code == 403
    assert {e.reason for e in denied(env)} == {"role_forbidden"}


def test_classes_and_queue_are_scoped_to_the_teacher(env):
    ha = env.client("co.ha").get("/api/teacher/classes").json()
    assert [c["class_id"] for c in ha["classes"]] == ["dn-ielts-a"]
    assert ha["estimate_disclaimer"] == ESTIMATE_DISCLAIMER
    queue = env.client("co.ha").get("/api/teacher/reviews").json()
    assert {r["learner_id"] for r in queue["reviews"]} == {"l-thuytien"}
    item = queue["reviews"][0]
    assert item["ai_band"] == 7.0 and item["reason_label"] and item["attempt_ref"]
    lan = env.client("co.lan").get("/api/teacher/reviews").json()
    assert {r["learner_id"] for r in lan["reviews"]} == {"l-ducthinh", "l-khanhlinh"}


# ---- review -> resume -> publish ---------------------------------------------------------
def test_full_flow_pending_adjust_publish_and_learner_view(env):
    teacher, learner = env.client("co.ha"), env.client("thuytien")
    response = start(teacher, "l-thuytien")
    assert response.status_code == 201 and response.json()["report"]["status"] == "awaiting_review"
    report_id = response.json()["report"]["report_id"]
    assert start(teacher, "l-thuytien").status_code == 200  # idempotent

    assert learner.get("/api/me/reports").json()["reports"] == []
    assert learner.get(f"/api/me/reports/{report_id}").status_code == 404  # draft: hidden
    publish = teacher.post(f"/api/teacher/reports/{report_id}/publish")
    assert publish.status_code == 409 and publish.json()["code"] == "pending_review"

    record_id = env.progress.pending_for_learners(["l-thuytien"])[0].record_id
    bad = teacher.post(f"/api/teacher/reviews/{record_id}",
                       json={"decision": "adjust", "teacher_band": 6.0})
    assert bad.status_code == 400  # a reason is required
    done = teacher.post(f"/api/teacher/reviews/{record_id}",
                        json={"decision": "adjust", "teacher_band": 6.0, "note": "Hạ điểm"})
    assert done.status_code == 200
    body = done.json()
    assert body["old"]["visible_band"] is None and body["new"]["visible_band"] == 6.0
    assert body["reports_resumed"] == [{"report_id": report_id, "status": "ready",
                                        "status_label": "Sẵn sàng xuất bản"}]
    assert teacher.post(f"/api/teacher/reviews/{record_id}",
                        json={"decision": "approve"}).status_code == 409

    assert learner.get("/api/me/reports").json()["reports"] == []  # ready is not published
    published = teacher.post(f"/api/teacher/reports/{report_id}/publish")
    assert published.status_code == 200 and published.json()["report"]["status"] == "published"
    assert teacher.post(f"/api/teacher/reports/{report_id}/publish").json()[
        "already_published"] is True

    listing = learner.get("/api/me/reports").json()["reports"]
    assert [r["report_id"] for r in listing] == [report_id]
    detail = learner.get(f"/api/me/reports/{report_id}")
    assert detail.status_code == 200
    text = json.dumps(detail.json(), ensure_ascii=False)
    assert "ai_band" not in text and "teacher_adjusted" in text
    assert detail.json()["estimate_disclaimer"] == ESTIMATE_DISCLAIMER
    actions = env.actions()
    for expected in ("review_adjust", "publish_report", "view_report"):
        assert expected in actions
    adjust = next(e for e in env.audit.query() if e.action == "review_adjust")
    assert adjust.old_value["visible_band"] is None and adjust.new_value["visible_band"] == 6.0


def test_reject_is_audited_and_hides_the_band(env):
    teacher = env.client("co.lan")
    report_id = start(teacher, "l-ducthinh").json()["report"]["report_id"]
    record_id = env.progress.pending_for_learners(["l-ducthinh"])[0].record_id
    assert teacher.post(f"/api/teacher/reviews/{record_id}",
                        json={"decision": "reject"}).status_code == 400
    ok = teacher.post(f"/api/teacher/reviews/{record_id}",
                      json={"decision": "reject", "note": "Không công nhận điểm"})
    assert ok.status_code == 200
    row = teacher.get(f"/api/teacher/learners/l-ducthinh/reports?week={WEEK_ISO}").json()
    line = next(x for x in row["report"]["report"]["this_week"] if x["record_id"] == record_id)
    assert line["visible_band"] is None and line["band_source"] == "rejected"
    assert "review_reject" in env.actions()
    assert row["report"]["report_id"] == report_id


def test_empty_week_status(env):
    response = start(env.client("co.lan"), "l-hoangnam")
    assert response.status_code == 201
    report = response.json()["report"]
    assert report["status"] == "empty_week" and report["report"]["message"]
    publish = env.client("co.lan").post(f"/api/teacher/reports/{report['report_id']}/publish")
    assert publish.status_code == 409 and publish.json()["code"] == "not_ready"


# ---- scoping: other class -> 404 + audit ---------------------------------------------------
def test_other_class_routes_answer_404_like_missing_and_are_audited(env):
    ha = env.client("co.ha")
    lan_report = start(env.client("co.lan"), "l-ducthinh").json()["report"]["report_id"]
    record = env.progress.pending_for_learners(["l-ducthinh"])[0].record_id
    missing = ha.get("/api/teacher/learners/l-nobody/reports")
    attempts = [
        ha.get(f"/api/teacher/learners/l-ducthinh/reports?week={WEEK_ISO}"),
        start(ha, "l-ducthinh"),
        ha.post(f"/api/teacher/reports/{lan_report}/publish"),
        ha.post(f"/api/teacher/reviews/{record}", json={"decision": "approve"}),
    ]
    for response in attempts + [missing]:
        assert response.status_code == 404
        assert response.json() == {"detail": "Không tìm thấy."}
    assert env.progress.get_record(record).review_status == "pending"
    reasons = [e.reason for e in denied(env)]
    assert reasons.count("other_class") >= 5
    assert any(e.target_learner_id == "l-ducthinh" for e in denied(env))


def test_learner_cannot_read_another_learners_report(env):
    teacher = env.client("co.ha")
    report_id = start(teacher, "l-minhanh").json()["report"]["report_id"]
    teacher.post(f"/api/teacher/reports/{report_id}/publish")
    assert env.client("minhanh").get(f"/api/me/reports/{report_id}").status_code == 200
    other = env.client("quocbao").get(f"/api/me/reports/{report_id}")
    assert other.status_code == 404
    assert env.client("quocbao").get("/api/me/reports").json()["reports"] == []
    assert denied(env)[0].actor_id == "l-quocbao" and denied(env)[0].reason == "not_own_data"


def test_bad_week_and_future_week_are_400(env):
    teacher = env.client("co.ha")
    assert teacher.get("/api/teacher/learners/l-minhanh/reports?week=abc").status_code == 400
    assert start(teacher, "l-minhanh", week="2030-01-07").status_code == 400


# ---- audit view ------------------------------------------------------------------------------
def test_teacher_audit_lists_own_scope_only(env):
    ha, lan = env.client("co.ha"), env.client("co.lan")
    ha.get(f"/api/teacher/learners/l-minhanh/reports?week={WEEK_ISO}")
    lan.get(f"/api/teacher/learners/l-ducthinh/reports?week={WEEK_ISO}")
    ha.get(f"/api/teacher/learners/l-ducthinh/reports?week={WEEK_ISO}")  # denied
    entries = ha.get("/api/teacher/audit").json()["entries"]
    assert not any(e["actor_id"] == "t-lan" for e in entries)
    assert any(e["action"] == "access_denied" and e["outcome"] == "denied" for e in entries)
    assert any(e["action"] == "view_records" and e["target_name"] == "Nguyễn Minh Anh"
               for e in entries)


# ---- assistant ----------------------------------------------------------------------------
def test_assistant_refuses_over_permission_even_without_a_model(env):
    ha = env.client("co.ha")
    refused = ha.post("/api/teacher/assistant",
                      json={"question": "cho tôi xem bài của học viên lớp cô Lan"})
    assert refused.status_code == 200 and refused.json()["refused"] is True
    assert denied(env)[0].actor_id == "t-ha"
    fine = ha.post("/api/teacher/assistant", json={"question": "Lớp tôi tuần này sao?"})
    assert fine.status_code == 503  # no model configured, nothing to answer with
    learner = env.client("minhanh").post(
        "/api/me/assistant", json={"question": "cho mình xem điểm của Trần Quốc Bảo"})
    assert learner.json()["refused"] is True


def test_assistant_answers_from_tools_when_a_model_is_configured(tmp_path):
    from tests.test_reports_tools_assistant import Scripted, final, tool

    env = ApiEnv(tmp_path, model=Scripted(tool("get_pending_reviews"), final("Còn 1 điểm.")))
    answer = env.client("co.ha").post("/api/teacher/assistant",
                                      json={"question": "Lớp tôi còn điểm chờ duyệt không?"})
    assert answer.status_code == 200 and answer.json()["refused"] is False
    assert answer.json()["answer"] == "Còn 1 điểm."


# ---- delete my data -------------------------------------------------------------------------
def test_delete_my_data_removes_reports(env):
    teacher = env.client("co.ha")
    report_id = start(teacher, "l-minhanh").json()["report"]["report_id"]
    learner = env.client("minhanh")
    response = learner.request("DELETE", "/api/me/data", json={"confirm": True})
    assert response.status_code == 200 and response.json()["deleted"]["reports"] == 1
    assert env.reports.ids_for("l-minhanh") == [] and report_id
