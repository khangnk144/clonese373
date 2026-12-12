"""Login, roles, ownership and "delete my data" over HTTP (auth ON). Needs fastapi."""

import pytest

pytest.importorskip("fastapi")  # the route tests run where the full dependencies are installed

from auth_api_support import (  # noqa: E402
    PASSWORD,
    Env,
    create_mock,
    create_speaking,
    create_writing,
    seeded_auth_db,
)

BAD = "Tên đăng nhập hoặc mật khẩu không đúng."


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return seeded_auth_db(tmp_path_factory.mktemp("auth-template"))


@pytest.fixture
def env(tmp_path, template):
    return Env(tmp_path, template)


# ---- login / me / logout ---------------------------------------------------------------
def test_login_sets_httponly_strict_cookie_and_returns_me(env):
    client = env.client()
    response = client.post("/api/auth/login", json={"username": "minhanh", "password": PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == "l-minhanh" and body["role"] == "learner"
    assert body["classes"] == [{"class_id": "dn-ielts-a", "name": "IELTS 6.5 – Lớp A (Đà Nẵng)"}]
    assert "password" not in str(body)
    cookie = response.headers["set-cookie"].lower()
    assert "ielts_session=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert "path=/" in cookie and "secure" not in cookie
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["display_name"] == "Nguyễn Minh Anh"


def test_cookie_is_secure_when_env_set(env, monkeypatch):
    monkeypatch.setenv("COOKIE_SECURE", "1")
    response = env.client().post("/api/auth/login",
                                 json={"username": "co.ha", "password": PASSWORD})
    assert "secure" in response.headers["set-cookie"].lower()


def test_login_failures_are_generic_and_audited(env):
    client = env.client()
    for name, password in (("minhanh", "wrong"), ("nobody", PASSWORD)):
        response = client.post("/api/auth/login", json={"username": name, "password": password})
        assert response.status_code == 401 and response.json() == {"detail": BAD}
        assert "set-cookie" not in response.headers
    assert env.actions().count("login_failed") == 2
    assert client.get("/api/auth/me").status_code == 401


def test_login_throttle_after_five_failures(env):
    client = env.client()
    for _ in range(5):
        assert client.post("/api/auth/login",
                           json={"username": "quocbao", "password": "x"}).status_code == 401
    locked = client.post("/api/auth/login", json={"username": "quocbao", "password": PASSWORD})
    assert locked.status_code == 429 and "Retry-After" in locked.headers
    assert "quocbao" not in locked.json()["detail"]
    assert env.client("thuytien")  # other accounts are unaffected
    env.clock[0] += 601
    assert env.client("quocbao")


def test_login_rejects_malformed_body(env):
    client = env.client()
    assert client.post("/api/auth/login", json={"username": "x"}).status_code == 400
    assert client.post("/api/auth/login", json={"username": "", "password": "x"}).status_code == 400


def test_logout_revokes_the_session(env):
    client = env.client("minhanh")
    token = client.cookies.get("ielts_session")
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set("ielts_session", token)  # replaying the old token must fail
    assert client.get("/api/auth/me").status_code == 401
    assert env.actions(actor_id="l-minhanh") == ["logout", "login"]
    assert env.client().post("/api/auth/logout").status_code == 200  # idempotent


def test_expired_session_is_refused(env):
    client = env.client("minhanh")
    env.clock[0] += 12 * 3600 + 1
    assert client.get("/api/auth/me").status_code == 401


def test_unauthenticated_requests_get_401_except_open_routes(env):
    client = env.client()
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/bank").status_code == 200
    assert client.get("/api/writing/bank").status_code == 200
    assert client.get("/api/mock/papers").status_code == 200
    for method, path in (("get", "/api/sessions"), ("get", "/api/srs/cards"),
                         ("post", "/api/mock/papers/1"), ("get", "/api/auth/me"),
                         ("get", "/api/placement/attempts/" + "a" * 32),
                         ("delete", "/api/me/data"), ("get", "/api/me/records")):
        response = getattr(client, method)(path)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Vui lòng đăng nhập."}
    audio = client.get("/api/placement/audio/missing.mp3")
    assert audio.status_code == 404  # reachable without login: a plain "not found"


def test_auth_off_keeps_old_behaviour(tmp_path):
    from fastapi.testclient import TestClient

    from api.server import create_app
    from evals.fixtures import make_service

    service, _ = make_service(tmp_path)
    app = create_app(lambda: service, service.store, tmp_path / "t", allowed_hosts=["testserver"],
                     auth_required=False)
    client = TestClient(app)
    assert client.get("/api/sessions").status_code == 200
    me = client.get("/api/auth/me").json()
    assert me["user_id"] == "local" and me["auth_required"] is False
    assert client.post("/api/auth/login", json={"username": "a", "password": "b"}).status_code == 400


# ---- roles -------------------------------------------------------------------------------
TEACHER = "Tài khoản giáo viên không làm bài luyện tập."


def test_teacher_cannot_use_practice_routes_but_can_read_banks(env):
    teacher = env.client("co.ha")
    attempt = "a" * 32
    calls = (("post", "/api/sessions", {"item_id": "sp-riverside", "mode": "part1"}),
             ("get", "/api/sessions", None), ("post", "/api/sessions/import", None),
             ("post", "/api/writing/attempts", {"item_id": "x", "essay": "y"}),
             ("get", f"/api/writing/attempts/{attempt}", None),
             ("get", "/api/srs/stats", None), ("get", "/api/srs/cards", None),
             ("post", "/api/srs/review", {"card_id": "c", "kind": "fill", "answer": "a"}),
             ("post", "/api/placement/attempts", {"request_id": "req-12345678"}),
             ("get", f"/api/placement/attempts/{attempt}", None),
             ("post", "/api/mock/papers/1", None), ("get", "/api/mock/whatever", None),
             ("get", "/api/me/records", None), ("delete", "/api/me/data", {"confirm": True}))
    for method, path, body in calls:
        response = teacher.request(method.upper(), path, json=body)
        assert response.status_code == 403, (method, path, response.text)
        assert response.json()["detail"] == TEACHER
    assert teacher.get("/api/bank").status_code == 200
    assert teacher.get("/api/writing/bank").status_code == 200
    assert teacher.get("/api/auth/me").json()["role"] == "teacher"


# ---- ownership ---------------------------------------------------------------------------
def test_speaking_session_is_private_to_its_owner(env):
    owner, other = env.client("minhanh"), env.client("quocbao")
    key = create_speaking(owner)
    assert owner.get(f"/api/sessions/{key}").status_code == 200
    assert [s["session_id"] for s in owner.get("/api/sessions").json()] == [key]
    assert other.get("/api/sessions").json() == []
    probes = (("get", f"/api/sessions/{key}"), ("delete", f"/api/sessions/{key}"),
              ("get", f"/api/sessions/{key}/export"), ("get", f"/api/sessions/{key}/trace"),
              ("post", f"/api/sessions/{key}/retry"), ("get", f"/api/sessions/{key[:8]}"),
              ("post", f"/api/sessions/{key}/begin-part2"))
    for method, path in probes:
        assert other.request(method.upper(), path).status_code == 404, path
    denied = [e for e in env.audit.query(actor_id="l-quocbao") if e.action == "access_denied"]
    assert len(denied) == len(probes) and denied[0].target_learner_id == "l-minhanh"
    assert denied[0].outcome == "denied" and denied[0].resource_kind == "speaking_session"
    missing = other.get("/api/sessions/" + "0" * 32)
    assert other.get(f"/api/sessions/{key}").json() == missing.json()  # no existence leak
    assert owner.get(f"/api/sessions/{key}").status_code == 200  # nothing was deleted


def test_imported_session_belongs_to_the_importer(env):
    owner = env.client("minhanh")
    key = create_speaking(owner)
    exported = owner.get(f"/api/sessions/{key}/export").content
    assert owner.delete(f"/api/sessions/{key}").status_code == 204
    importer = env.client("quocbao")
    response = importer.post("/api/sessions/import", content=exported,
                             headers={"content-type": "application/json"})
    assert response.status_code == 201, response.text
    assert importer.get(f"/api/sessions/{key}").status_code == 200
    assert owner.get(f"/api/sessions/{key}").status_code == 404


def test_writing_attempt_is_private_to_its_owner(env):
    owner, other = env.client("minhanh"), env.client("quocbao")
    attempt_id = create_writing(owner)
    assert owner.get(f"/api/writing/attempts/{attempt_id}").status_code == 200
    for method, path in (("get", f"/api/writing/attempts/{attempt_id}"),
                         ("post", f"/api/writing/attempts/{attempt_id}/retry"),
                         ("get", f"/api/writing/attempts/{attempt_id}/trace"),
                         ("delete", f"/api/writing/attempts/{attempt_id}")):
        response = other.request(method.upper(), path)
        assert response.status_code == 404, path
        assert response.json() == {"detail": "Không tìm thấy bài viết local này."}
    assert owner.get(f"/api/writing/attempts/{attempt_id}").status_code == 200
    assert env.auth.owner_of("writing_attempt", attempt_id) == "l-minhanh"
    assert "access_denied" in env.actions(actor_id="l-quocbao")
    assert owner.delete(f"/api/writing/attempts/{attempt_id}").status_code == 204
    assert env.auth.owner_of("writing_attempt", attempt_id) is None


def test_mock_exam_is_private_to_its_owner(env):
    owner, other = env.client("minhanh"), env.client("quocbao")
    exam_id = create_mock(owner)
    assert owner.get(f"/api/mock/{exam_id}").status_code == 200
    for method, path in (("get", f"/api/mock/{exam_id}"), ("post", f"/api/mock/{exam_id}/reopen"),
                         ("post", f"/api/mock/{exam_id}/retry")):
        assert other.request(method.upper(), path).status_code == 404, path
    chat = other.post(f"/api/mock/{exam_id}/chat", json={"text": "hi"})
    assert chat.status_code == 404
    checkpoint = {"revision": 0, "skill": "listening", "cursor": 0, "answers": {}, "marks": []}
    assert other.put(f"/api/mock/{exam_id}", json=checkpoint).status_code == 404
    assert owner.put(f"/api/mock/{exam_id}", json=checkpoint).status_code == 200
    assert "access_denied" in env.actions(actor_id="l-quocbao")


def test_mock_trace_and_delete_are_owner_only_and_remove_the_trace(env):
    owner, other = env.client("minhanh"), env.client("quocbao")
    exam_id = create_mock(owner)
    trace = owner.get(f"/api/mock/{exam_id}/trace")
    assert trace.status_code == 200 and trace.json()[0]["event"] == "run_started"
    assert other.get(f"/api/mock/{exam_id}/trace").status_code == 404
    assert other.delete(f"/api/mock/{exam_id}").status_code == 404
    run_id = trace.json()[0]["run_id"]
    assert (env.tmp_path / "traces" / f"{run_id}.jsonl").exists()
    assert owner.delete(f"/api/mock/{exam_id}").status_code == 204
    assert not (env.tmp_path / "traces" / f"{run_id}.jsonl").exists()
    assert owner.get(f"/api/mock/{exam_id}").status_code == 404
    assert env.auth.owner_of("mock_exam", exam_id) is None
    assert "delete_data" in env.actions(actor_id="l-minhanh")


def test_placement_attempt_is_private_and_registered(env):
    owner, other = env.client("minhanh"), env.client("quocbao")
    started = owner.post("/api/placement/attempts", json={"request_id": "req-12345678"})
    attempt_id = started.json()["attempt_id"]
    assert env.auth.owner_of("placement_attempt", attempt_id) == "l-minhanh"
    assert owner.get(f"/api/placement/attempts/{attempt_id}").status_code == 200
    assert other.get(f"/api/placement/attempts/{attempt_id}").status_code == 404
    denied = [e for e in env.audit.query(actor_id="l-quocbao") if e.action == "access_denied"]
    assert denied and denied[0].resource_kind == "placement_attempt"


def test_srs_uses_the_caller_and_refuses_spoofed_learner_id(env):
    mine, other = env.client("minhanh"), env.client("quocbao")
    card = {"word": "resilient", "meaning": "kiên cường", "example": "She stayed resilient."}
    assert mine.post("/api/srs/cards", json=card).status_code == 201
    assert env.srs.list_cards("l-minhanh") and not env.srs.list_cards("local")
    assert len(mine.get("/api/srs/cards").json()) == 1
    assert other.get("/api/srs/cards").json() == []
    spoof = other.get("/api/srs/cards", params={"learner_id": "l-minhanh"})
    assert spoof.status_code == 403
    assert other.get("/api/srs/stats", params={"learner_id": "l-minhanh"}).status_code == 403
    assert other.get("/api/srs/cards", params={"learner_id": "l-quocbao"}).status_code == 200
    placement = other.post("/api/placement/attempts", params={"learner_id": "l-minhanh"},
                           json={"request_id": "req-12345678"})
    assert placement.status_code == 403
    denied = [e for e in env.audit.query(actor_id="l-quocbao") if e.action == "access_denied"]
    assert len(denied) == 3 and denied[0].reason == "learner_id_mismatch"


# ---- records and deletion ------------------------------------------------------------------
def test_my_records_hide_bands_that_are_pending_or_rejected(env):
    base = {"learner_id": "l-minhanh", "skill": "writing", "uc": "uc02", "task": "task2"}
    env.progress.record_score(attempt_ref="a1", ai_band=6.0, confidence="high", **base)
    pending = env.progress.record_score(attempt_ref="a2", ai_band=6.0, escalated=True, **base)
    client = env.client("minhanh")
    body = client.get("/api/me/records").json()
    assert "AI chấm" in body["estimate_disclaimer"]
    by_status = {r["review_status"]: r for r in body["records"]}
    assert by_status["not_required"]["visible_band"] == 6.0
    assert by_status["not_required"]["band_source"] == "ai_estimate"
    assert by_status["pending"]["visible_band"] is None
    assert by_status["pending"]["band_source"] == "pending_review"
    assert by_status["pending"]["criteria"] is None
    assert all(r["estimate_disclaimer"] and r["label"] for r in body["records"])
    env.progress.apply_review(pending.record_id, decision="adjust", reviewer_id="t-ha",
                              teacher_band=5.5)
    adjusted = [r for r in client.get("/api/me/records").json()["records"]
                if r["review_status"] == "adjusted"][0]
    assert adjusted["visible_band"] == 5.5 and adjusted["band_source"] == "teacher_adjusted"
    assert env.client("quocbao").get("/api/me/records").json()["records"] == []
    assert "view_records" in env.actions(actor_id="l-minhanh")


def test_anonymous_placement_requires_login_before_result_and_claims_on_login(env):
    anon = env.client()
    started = anon.post("/api/placement/attempts", json={"request_id": "req-anon-1234"})
    assert started.status_code == 201
    attempt_id = started.json()["attempt_id"]
    assert anon.get(f"/api/placement/attempts/{attempt_id}").status_code == 200
    assert anon.post(f"/api/placement/attempts/{attempt_id}/finalize").status_code == 401
    assert anon.get(f"/api/placement/attempts/{attempt_id}/result").status_code == 401
    # Log in with the same client (keeping the guest placement cookie) -> ownership is claimed.
    assert anon.post("/api/auth/login", json={"username": "minhanh", "password": "Demo@2026"}).status_code == 200
    assert anon.get(f"/api/placement/attempts/{attempt_id}/result").status_code == 200
    assert env.auth.owner_of("placement_attempt", attempt_id) == "l-minhanh"


def test_guest_asking_for_someone_elses_attempt_gets_404_not_500(env):
    owner = env.client()
    attempt_id = owner.post("/api/placement/attempts",
                            json={"request_id": "req-anon-owner"}).json()["attempt_id"]
    other = env.client()
    assert other.post("/api/placement/attempts",
                      json={"request_id": "req-anon-other"}).status_code == 201
    response = other.get(f"/api/placement/attempts/{attempt_id}")
    assert response.status_code == 404
    assert response.json()["code"] == "attempt_not_found"


def test_delete_my_data_removes_only_the_callers_data(env):
    mine, other = env.client("minhanh"), env.client("quocbao")
    ids = {"speaking": create_speaking(mine), "writing": create_writing(mine),
           "mock": create_mock(mine)}
    theirs = {"speaking": create_speaking(other), "writing": create_writing(other),
              "mock": create_mock(other)}
    card = {"word": "resilient", "meaning": "kiên cường", "example": "She stayed resilient."}
    mine.post("/api/srs/cards", json=card)
    other.post("/api/srs/cards", json=card)
    attempt_id = mine.post("/api/placement/attempts",
                           json={"request_id": "req-12345678"}).json()["attempt_id"]
    env.progress.record_score(learner_id="l-minhanh", skill="writing", uc="uc02",
                              attempt_ref="a1", ai_band=6.0)
    env.progress.set_weekly_targets("l-minhanh", {"writing": 1}, "t-ha")
    env.progress.record_activity("l-minhanh", "vocab_review", 3)
    env.progress.record_score(learner_id="l-quocbao", skill="writing", uc="uc02",
                              attempt_ref="b1", ai_band=6.0)
    env.audit.record(actor_id="t-ha", actor_role="teacher", action="view_report",
                     target_learner_id="l-minhanh")

    assert mine.request("DELETE", "/api/me/data", json={"confirm": False}).status_code == 400
    assert mine.get(f"/api/sessions/{ids['speaking']}").status_code == 200
    response = mine.request("DELETE", "/api/me/data", json={"confirm": True})
    assert response.status_code == 200, response.text
    deleted = response.json()["deleted"]
    assert deleted["progress"] == 4 and deleted["srs_cards"] == 1
    assert deleted["writing_attempts"] == 1 and deleted["speaking_sessions"] == 1
    assert deleted["mock_exams"] == 1 and deleted["placement_attempts"] == 1
    assert deleted["owner_rows"] == 4 and deleted["audit_entries"] >= 2
    assert "warnings" not in response.json()

    assert mine.get(f"/api/sessions/{ids['speaking']}").status_code == 404
    assert mine.get(f"/api/writing/attempts/{ids['writing']}").status_code == 404
    assert mine.get(f"/api/mock/{ids['mock']}").status_code == 404
    assert attempt_id not in env.placement.attempts
    assert mine.get("/api/srs/cards").json() == []
    assert env.progress.counts("l-minhanh") == {
        "score_records": 0, "weekly_targets": 0, "activities": 0}
    assert env.auth.owned_ids("writing_attempt", "l-minhanh") == []
    tombstones = [e for e in env.audit.query(target_learner_ids=["l-minhanh"])]
    assert [e.action for e in tombstones] == ["delete_data"]

    assert other.get(f"/api/sessions/{theirs['speaking']}").status_code == 200
    assert other.get(f"/api/writing/attempts/{theirs['writing']}").status_code == 200
    assert other.get(f"/api/mock/{theirs['mock']}").status_code == 200
    assert len(other.get("/api/srs/cards").json()) == 1
    assert env.progress.counts("l-quocbao")["score_records"] == 2
