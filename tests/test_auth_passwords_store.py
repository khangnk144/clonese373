import json
import sqlite3
from pathlib import Path

import pytest

from agent.auth import (
    AuthStore,
    InvalidCredentials,
    LoginLocked,
    PermissionDenied,
    Principal,
    can_view_learner,
    require_learner,
    require_teacher,
    require_view_learner,
)
from agent.auth.models import User
from agent.auth.passwords import ITERATIONS, hash_password, verify_password
from agent.auth.store import SESSION_TTL_SECONDS, token_hash

ACCOUNTS = Path(__file__).resolve().parents[1] / "data" / "demo" / "accounts.json"
PASSWORD = "Demo@2026"


class Clock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(tmp_path, clock):
    auth = AuthStore(tmp_path / "auth.sqlite3", clock=clock)
    auth.seed_from_file(ACCOUNTS, PASSWORD)
    return auth


def test_password_format_and_verify():
    stored = hash_password("s3cret")
    algorithm, iterations, salt, digest = stored.split("$")
    assert algorithm == "pbkdf2_sha256" and int(iterations) >= 310000 == ITERATIONS
    assert salt and digest and "s3cret" not in stored
    assert verify_password("s3cret", stored)
    assert not verify_password("S3cret", stored)
    assert hash_password("s3cret") != stored  # random salt


@pytest.mark.parametrize("bad", ["", "x", "a$b$c$d", "pbkdf2_sha256$x$AA==$AA==",
                                 "pbkdf2_sha256$10$!!$!!", "md5$1$AA==$AA=="])
def test_malformed_hash_never_matches(bad):
    assert verify_password("anything", bad) is False


def test_weak_iterations_refused():
    with pytest.raises(ValueError):
        hash_password("x", iterations=1000)


def test_seed_matches_contract_and_is_idempotent(store):
    data = json.loads(ACCOUNTS.read_text(encoding="utf-8"))
    assert data["simulated"] is True
    assert len(data["users"]) == 8 and len(data["classes"]) == 2
    again = store.seed_from_file(ACCOUNTS, PASSWORD)
    assert again == {"classes": 2, "users_created": 0, "users_updated": 8}
    assert {u.user_id for u in store.learners_of_teacher("t-ha")} == {
        "l-minhanh", "l-quocbao", "l-thuytien"}
    assert {u.user_id for u in store.learners_of_teacher("t-lan")} == {
        "l-ducthinh", "l-khanhlinh", "l-hoangnam"}
    assert store.class_of("l-minhanh").class_id == "dn-ielts-a"
    assert store.get_user("l-minhanh").consent_code == "SIM-2026-001"
    assert store.get_user("nobody") is None


def test_seed_hash_kept_when_password_unchanged(store):
    with store.connect() as db:
        before = db.execute("SELECT password_hash FROM users WHERE user_id='t-ha'").fetchone()[0]
    store.seed_from_file(ACCOUNTS, PASSWORD)
    with store.connect() as db:
        assert db.execute(
            "SELECT password_hash FROM users WHERE user_id='t-ha'").fetchone()[0] == before
    store.seed_from_file(ACCOUNTS, "Other@2026")
    assert store.authenticate("co.ha", "Other@2026").user_id == "t-ha"


def test_login_session_roundtrip_and_logout(store, clock):
    user = store.authenticate("MinhAnh", PASSWORD)  # case-insensitive username
    token = store.create_session(user.user_id)
    assert len(token) >= 40
    principal = store.principal_for_token(token)
    assert principal == Principal(user_id="l-minhanh", role="learner",
                                  display_name="Nguyễn Minh Anh", class_ids=["dn-ielts-a"])
    assert store.principal_for_token(token + "x") is None
    assert store.principal_for_token(None) is None
    assert store.revoke_session(token) is True
    assert store.principal_for_token(token) is None
    assert store.revoke_session(token) is False


def test_only_token_hash_is_stored(store):
    token = store.create_session("t-ha")
    with sqlite3.connect(store.path) as db:
        rows = db.execute("SELECT token_hash FROM login_sessions").fetchall()
    assert rows == [(token_hash(token),)] and token not in rows[0][0]


def test_session_expires_after_12_hours(store, clock):
    token = store.create_session("t-ha")
    clock.now += SESSION_TTL_SECONDS - 1
    assert store.principal_for_token(token) is not None
    clock.now += 2
    assert store.principal_for_token(token) is None


def test_teacher_principal_has_taught_classes(store):
    token = store.create_session("t-lan")
    assert store.principal_for_token(token).class_ids == ["dn-ielts-b"]


def test_wrong_password_and_unknown_user_look_the_same(store):
    for name, pw in (("minhanh", "nope"), ("ghost", PASSWORD)):
        with pytest.raises(InvalidCredentials) as exc:
            store.authenticate(name, pw)
        assert str(exc.value) == "Tên đăng nhập hoặc mật khẩu không đúng."


def test_throttle_locks_after_five_failures_then_expires(store, clock):
    for _ in range(5):
        with pytest.raises(InvalidCredentials):
            store.authenticate("minhanh", "bad")
    with pytest.raises(LoginLocked):  # even the right password is refused
        store.authenticate("minhanh", PASSWORD)
    clock.now += 599
    with pytest.raises(LoginLocked):
        store.authenticate("minhanh", PASSWORD)
    clock.now += 5
    assert store.authenticate("minhanh", PASSWORD).user_id == "l-minhanh"
    # other usernames are unaffected during a lock
    for _ in range(5):
        with pytest.raises(InvalidCredentials):
            store.authenticate("quocbao", "bad")
    assert store.authenticate("thuytien", PASSWORD)


def test_failures_outside_window_do_not_count_and_success_resets(store, clock):
    for _ in range(4):
        with pytest.raises(InvalidCredentials):
            store.authenticate("minhanh", "bad")
    clock.now += 601
    with pytest.raises(InvalidCredentials):
        store.authenticate("minhanh", "bad")
    assert store.authenticate("minhanh", PASSWORD)  # not locked
    for _ in range(4):
        with pytest.raises(InvalidCredentials):
            store.authenticate("minhanh", "bad")
    store.authenticate("minhanh", PASSWORD)  # success clears the counter
    with pytest.raises(InvalidCredentials):
        store.authenticate("minhanh", "bad")
    assert store.authenticate("minhanh", PASSWORD)


def test_ownership_first_owner_wins_and_kinds_validated(store):
    store.set_owner("writing_attempt", "w1", "l-minhanh")
    store.set_owner("writing_attempt", "w1", "l-quocbao")
    assert store.owner_of("writing_attempt", "w1") == "l-minhanh"
    assert store.owner_of("writing_attempt", "zzz") is None
    store.set_owner("speaking_session", "s1", "l-minhanh")
    assert store.owned_ids("writing_attempt", "l-quocbao") == []
    assert store.owned_ids("writing_attempt", "l-minhanh") == ["w1"]
    with pytest.raises(ValueError):
        store.set_owner("bogus", "x", "l-minhanh")
    assert store.delete_owners_of("l-minhanh") == 2
    assert store.owner_of("writing_attempt", "w1") is None


def test_find_user_by_name(store):
    assert [u.user_id for u in store.find_user_by_name("Lan")] == ["t-lan"]
    assert [u.user_id for u in store.find_user_by_name("minhanh")] == ["l-minhanh"]
    assert store.find_user_by_name("  ") == []


def test_policy(store):
    ha = store.principal_for(store.get_user("t-ha"))
    minh = store.principal_for(store.get_user("l-minhanh"))
    assert can_view_learner(minh, "l-minhanh", store)
    assert not can_view_learner(minh, "l-quocbao", store)
    assert can_view_learner(ha, "l-quocbao", store)
    assert not can_view_learner(ha, "l-ducthinh", store)
    with pytest.raises(PermissionDenied) as exc:
        require_view_learner(minh, "l-quocbao", store)
    assert exc.value.code == "not_own_data"
    with pytest.raises(PermissionDenied) as exc:
        require_view_learner(ha, "l-ducthinh", store)
    assert exc.value.code == "other_class"
    require_view_learner(ha, "l-minhanh", store)
    with pytest.raises(PermissionDenied) as exc:
        require_learner(ha)
    assert exc.value.code == "role_forbidden"
    with pytest.raises(PermissionDenied):
        require_teacher(minh)
    require_learner(minh)
    require_teacher(ha)


def test_new_user_without_password_refused(store):
    with pytest.raises(ValueError):
        store.upsert_user(User(user_id="x", username="x", display_name="X", role="learner"))
