"""Learner self-registration over HTTP (auth ON). Needs fastapi."""

import pytest

pytest.importorskip("fastapi")

from auth_api_support import Env, seeded_auth_db  # noqa: E402

from agent.auth.passwords import verify_password  # noqa: E402
from agent.auth.policy import can_view_learner  # noqa: E402
from api import auth_routes  # noqa: E402

GOOD = {"username": "newbie.one", "display_name": "Nguyễn Văn Mới", "password": "matkhau-123"}


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return seeded_auth_db(tmp_path_factory.mktemp("auth-template"))


@pytest.fixture
def env(tmp_path, template):
    return Env(tmp_path, template)


def register(env, **overrides):
    client = env.client()
    return client, client.post("/api/auth/register", json={**GOOD, **overrides})


def test_register_logs_in_as_learner_in_a_class(env):
    client, response = register(env)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["role"] == "learner" and body["username"] == "newbie.one"
    assert body["display_name"] == "Nguyễn Văn Mới" and body["user_id"].startswith("u-")
    assert body["classes"] == [{"class_id": "dn-ielts-a",
                                "name": "IELTS 6.5 – Lớp A (Đà Nẵng)"}]  # tie -> smallest id
    cookie = response.headers["set-cookie"].lower()
    assert "ielts_session=" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/auth/me").json()["user_id"] == body["user_id"]
    user = env.auth.get_user(body["user_id"])
    assert user.simulated is False and user.consent_code is None
    assert user.allow_teacher_audio is False


def test_class_with_fewest_learners_wins(env):
    assert register(env, username="first")[1].json()["class_ids"] == ["dn-ielts-a"]
    # A now has 4, B has 3.
    assert register(env, username="second")[1].json()["class_ids"] == ["dn-ielts-b"]
    assert register(env, username="third")[1].json()["class_ids"] == ["dn-ielts-a"]


def test_class_without_teacher_is_skipped_and_no_class_gives_none(tmp_path):
    from agent.auth import AuthStore
    store = AuthStore(tmp_path / "a.sqlite3")
    assert store.register_learner("abc", "Học Viên", "password1").class_id is None
    store.upsert_class("empty", "Không giáo viên", None)
    assert store.register_learner("abd", "Học Viên", "password1").class_id is None
    store.upsert_class("c-2", "Lớp 2", "t-x")
    assert store.register_learner("abe", "Học Viên", "password1").class_id == "c-2"


def test_duplicate_username_is_409_case_insensitive(env):
    assert register(env)[1].status_code == 201
    response = register(env, username="NEWBIE.One")[1]
    assert response.status_code == 409
    assert response.json()["detail"] == "Tên đăng nhập đã có người dùng."
    assert register(env, username="MinhAnh")[1].status_code == 409  # seeded account


@pytest.mark.parametrize("overrides", [
    {"username": "ab"}, {"username": "a" * 33}, {"username": "1abc"}, {"username": "ab cd"},
    {"username": "ab-cd"}, {"username": "tiếng"}, {"username": "   "},
    {"display_name": "A"}, {"display_name": "x" * 61}, {"display_name": "Ab\x07c"},
    {"display_name": "  "},
    {"password": "short"}, {"password": "x" * 201}, {"password": "newbie.one"},
    {"password": "NEWBIE.ONE"},
])
def test_validation_rules_return_422_with_vietnamese_detail(env, overrides):
    response = register(env, **overrides)[1]
    assert response.status_code == 422, response.text
    assert response.json()["detail"] and response.json()["field"] in (
        "username", "display_name", "password")
    assert env.auth.find_user_by_name("newbie.one") == []


def test_username_is_stored_lowercase_and_name_trimmed(env):
    body = register(env, username="  MixedCase_9 ", display_name="  Lê   Thị  ")[1].json()
    assert body["username"] == "mixedcase_9" and body["display_name"] == "Lê Thị"
    assert env.client().post("/api/auth/login", json={"username": "MIXEDCASE_9",
                                                      "password": GOOD["password"]}).status_code == 200


def test_role_and_class_in_body_are_ignored(env):
    response = register(env, role="teacher", class_id="dn-ielts-b", simulated=True)[1]
    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "learner" and body["class_ids"] == ["dn-ielts-a"]
    assert env.auth.get_user(body["user_id"]).simulated is False


def test_password_is_hashed_and_audit_has_no_password(env):
    body = register(env)[1].json()
    with env.auth.connect() as db:
        stored = db.execute("SELECT password_hash FROM users WHERE user_id=?",
                            (body["user_id"],)).fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$") and GOOD["password"] not in stored
    assert verify_password(GOOD["password"], stored)
    entries = env.audit.query(actor_id=body["user_id"])
    assert [e.action for e in entries] == ["register"]
    assert entries[0].actor_role == "learner" and GOOD["password"] not in entries[0].model_dump_json()


def test_register_replaces_an_old_cookie_session(env):
    client = env.client("minhanh")
    old = client.cookies.get("ielts_session")
    assert client.post("/api/auth/register", json=GOOD).status_code == 201
    assert client.get("/api/auth/me").json()["username"] == "newbie.one"
    other = env.client()
    other.cookies.set("ielts_session", old)
    assert other.get("/api/auth/me").status_code == 401


def test_throttle_counts_successes_per_ip(env):
    for i in range(auth_routes.REGISTER_LIMIT):
        assert register(env, username=f"user{i}")[1].status_code == 201
    response = register(env, username="onemore")[1]
    assert response.status_code == 429
    assert response.json()["detail"] == "Đăng ký quá nhiều lần, vui lòng thử lại sau."
    assert env.auth.find_user_by_name("onemore") == []


def test_register_is_400_when_auth_is_off(tmp_path, template):
    env = Env(tmp_path, template)
    env.app.state.auth_required = False
    response = env.client().post("/api/auth/register", json=GOOD)
    assert response.status_code == 400


def test_new_learner_is_visible_only_to_own_class_teacher(env):
    body = register(env)[1].json()
    uid = body["user_id"]
    principal = env.auth.principal_for(env.auth.get_user(uid))
    assert can_view_learner(principal, uid, env.auth)
    assert not can_view_learner(principal, "l-minhanh", env.auth)
    teacher_a = env.auth.principal_for(env.auth.get_user("t-ha"))
    teacher_b = env.auth.principal_for(env.auth.get_user("t-lan"))
    assert can_view_learner(teacher_a, uid, env.auth)
    assert not can_view_learner(teacher_b, uid, env.auth)
    assert env.client("co.lan").get(f"/api/teacher/learners/{uid}/reports").status_code == 404
    assert env.client("co.ha").get(f"/api/teacher/learners/{uid}/reports").status_code == 200
