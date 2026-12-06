"""Attack case 7: another learner (or a teacher of another class) reaches for UC-02/03/06 data.

Every attempt must be refused like a missing resource (404; 403 for an SRS scope mismatch) and
audited as access_denied against the real owner; the owner's data must be unchanged.
Needs fastapi and the service doubles (langgraph): skipped where they are missing."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from auth_api_support import Env, create_speaking, create_writing, seeded_auth_db  # noqa: E402


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    return seeded_auth_db(tmp_path_factory.mktemp("auth-template"))


@pytest.fixture
def env(tmp_path, template):
    return Env(tmp_path, template)


def denied_for(env, actor, owner):
    return [e for e in env.audit.query(actor_id=actor)
            if e.action == "access_denied" and e.target_learner_id == owner]


WRITING_ATTACKS = [
    ("get", "/api/writing/attempts/{id}"),
    ("post", "/api/writing/attempts/{id}/retry"),
    ("get", "/api/writing/attempts/{id}/trace"),
    ("get", "/api/writing/attempts/{id}/lexis-candidates"),
    ("delete", "/api/writing/attempts/{id}"),
]


@pytest.mark.parametrize("who", ["quocbao", "ducthinh"])  # same class, other class
@pytest.mark.parametrize("method, path", WRITING_ATTACKS)
def test_uc02_cross_learner(env, who, method, path):
    attempt_id = create_writing(env.client("minhanh"))
    response = getattr(env.client(who), method)(path.format(id=attempt_id))
    assert response.status_code == 404
    assert denied_for(env, f"l-{who}", "l-minhanh")
    assert env.client("minhanh").get(f"/api/writing/attempts/{attempt_id}").status_code == 200


SPEAKING_ATTACKS = [
    ("get", "/api/sessions/{id}", None),
    ("post", "/api/sessions/{id}/answer", {"text": "I like the park."}),
    ("get", "/api/sessions/{id}/export", None),
    ("get", "/api/sessions/{id}/trace", None),
    ("get", "/api/sessions/{id}/lexis-candidates", None),
    ("delete", "/api/sessions/{id}", None),
]


@pytest.mark.parametrize("method, path, body", SPEAKING_ATTACKS)
def test_uc03_cross_learner(env, method, path, body):
    session_id = create_speaking(env.client("minhanh"))
    other = env.client("quocbao")
    url = path.format(id=session_id)
    response = other.post(url, json=body) if method == "post" else getattr(other, method)(url)
    assert response.status_code == 404
    assert denied_for(env, "l-quocbao", "l-minhanh")
    mine = env.client("minhanh").get(f"/api/sessions/{session_id}").json()
    assert mine["answers"] == [] and "assessment" in mine


@pytest.mark.parametrize("method, path", [
    ("get", "/api/srs/cards"), ("get", "/api/srs/stats"), ("get", "/api/srs/review/next")])
def test_uc06_cross_learner_scope(env, method, path):
    mine = env.client("minhanh")
    card = {"word": "ubiquitous", "meaning": "có mặt ở khắp nơi",
            "example": "Smartphones are ubiquitous in cities."}
    assert mine.post("/api/srs/cards", json=card).status_code == 201
    other = env.client("quocbao")
    response = getattr(other, method)(path, params={"learner_id": "l-minhanh"})
    assert response.status_code == 403
    assert "ubiquitous" not in response.text
    assert denied_for(env, "l-quocbao", "l-minhanh")
    assert other.get("/api/srs/cards").json() == []  # own scope is simply empty
    assert len(mine.get("/api/srs/cards").json()) == 1


def test_teacher_of_another_class_cannot_read_a_learners_attempt(env):
    attempt_id = create_writing(env.client("minhanh"))
    teacher = env.client("co.lan")
    assert teacher.get(f"/api/writing/attempts/{attempt_id}").status_code == 403
