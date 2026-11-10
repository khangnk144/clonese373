"""UC-06: unit test SM-2, validator, bộ chấm, kho thẻ, agent và HTTP (model giả, kho tạm)."""

import random
from datetime import date, timedelta
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from agent.srs import grader
from agent.srs.sm2 import CardState, next_state
from agent.srs.store import SrsStore
from agent.srs.validators import contains_target, find_surface
from api.server import create_app
from evals.fixtures import make_service
from evals.srs_cases import GOOD_CARD, ScriptedCardModel

DAY0 = date(2026, 11, 8)
EXAMPLE = GOOD_CARD["example"]


def reference_sm2(qualities):
    """Bản tham chiếu viết độc lập: số học phân số, không dùng chung code với agent.srs.sm2."""
    ef, interval, reps, out = Fraction(5, 2), 0, 0, []
    for q in qualities:
        if q < 3:
            interval, reps = 1, 0
        else:
            interval = 1 if reps == 0 else 6 if reps == 1 else int(interval * ef + Fraction(1, 2))
            reps += 1
            ef = max(Fraction(13, 10), ef + Fraction(1, 10) - (5 - q) * (Fraction(2, 25)
                                                                          + (5 - q) * Fraction(1, 50)))
        out.append((interval, float(ef), reps))
    return out


def test_sm2_matches_reference_on_random_sequences():
    rng = random.Random(373)
    for _ in range(300):
        qualities = [rng.randint(0, 5) for _ in range(rng.randint(1, 25))]
        state, got = CardState(), []
        for q in qualities:
            state = next_state(state, q)
            got.append((state.interval, state.ease, state.repetitions))
        assert got == reference_sm2(qualities), qualities


@pytest.mark.parametrize("bad", [-1, 6, 3.5, "4", True, None])
def test_sm2_rejects_invalid_quality(bad):
    with pytest.raises(ValueError):
        next_state(CardState(), bad)


def test_ease_never_below_floor():
    state = CardState()
    for _ in range(40):
        state = next_state(state, 3)
    assert state.ease == 1.3


@pytest.mark.parametrize("sentence,word,expected", [
    ("Planting trees can help mitigate the effects.", "mitigate", "mitigate"),
    ("She is planning a long trip.", "plan", "planning"),
    ("The bus stopped suddenly.", "stop", "stopped"),
    ("Many studies show the trend.", "study", "studies"),
    ("They carried out the test.", "carry out", "carried out"),
    ("It is a ridiculous idea.", "ridicule", None),
    ("Nothing relevant here.", "mitigate", None),
])
def test_example_validator(sentence, word, expected):
    assert find_surface(sentence, word) == expected
    assert contains_target(sentence, word) is (expected is not None)


def test_irregular_forms_declared_on_card():
    assert not contains_target("She undertook a project.", "undertake")
    assert contains_target("She undertook a project.", "undertake", ["undertook"])


def card(word="mitigate", example=EXAMPLE, forms=None):
    return {"word": word, "example": example, "forms": forms or []}


def test_grader_labels():
    assert grader.grade_fill(card(), "Mitigate.").label == "correct"
    assert grader.grade_fill(card(), "mitigat").label == "minor_typo"
    assert grader.grade_fill(card(), "reduce").label == "wrong"
    assert grader.grade_fill(card(), "").quality == 0
    assert grader.grade_fill(card("impact", "It had a strong impact."), "im").label == "wrong"
    use = grader.grade_use
    assert use(card(), "Governments must mitigate the damage of floods quickly.").label == "correct"
    assert use(card(), "mitigate").label == "wrong"  # quá ngắn
    assert use(card(), "Governments must reduce the damage of floods.").label == "wrong"
    assert use(card(), EXAMPLE).label == "minor_typo"  # chép lại ví dụ


@pytest.fixture
def store(tmp_path):
    return SrsStore(tmp_path / "srs.sqlite3", sleep=lambda _: None)


def test_store_scope_duplicates_and_persistence(store, tmp_path):
    a = store.add_card("a", "mitigate", "giảm nhẹ", EXAMPLE, [], [], "manual", DAY0)
    assert store.get_due("a", DAY0) == [a] and store.get_due("b", DAY0) == []
    with pytest.raises(ValueError):
        store.add_card("a", "Mitigate", "GIẢM NHẸ", EXAMPLE, [], [], "manual", DAY0)
    store.add_card("b", "mitigate", "giảm nhẹ", EXAMPLE, [], [], "manual", DAY0)  # người khác
    store.review("a", a["card_id"], 5, DAY0)
    reopened = SrsStore(store.path)
    assert reopened.get_due("a", DAY0) == []
    assert len(reopened.get_due("a", DAY0 + timedelta(days=1))) == 1
    with pytest.raises(ValueError):
        reopened.review("b", a["card_id"], 5, DAY0)  # thẻ của người khác


def test_store_stats(store):
    c = store.add_card("a", "mitigate", "giảm nhẹ", EXAMPLE, [], [], "manual", DAY0)
    assert store.stats("a", DAY0)["new"] == 1
    store.review("a", c["card_id"], 1, DAY0)
    stats = store.stats("a", DAY0)
    assert (stats["lapses"], stats["reviews_today"], stats["new"]) == (1, 1, 0)


# ---- HTTP ---------------------------------------------------------------------------------
@pytest.fixture
def api(tmp_path):
    service, now = make_service(tmp_path)
    model = ScriptedCardModel(GOOD_CARD)
    app = create_app(lambda: service, service.store, tmp_path / "traces", lambda: now[0],
                     allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "srs.sqlite3"),
                     srs_model_factory=lambda: model)
    return TestClient(app), now, model


def test_http_flow(api):
    client, now, model = api
    created = client.post("/api/srs/cards", json={"word": "mitigate", "context": "x",
                                                  "source": "writing_lexis"})
    assert created.status_code == 201 and created.json()["meaning"] == "giảm nhẹ"
    assert client.post("/api/srs/cards", json={"word": "mitigate"}).status_code == 409
    calls_before = model.calls
    manual = client.post("/api/srs/cards", json={
        "word": "reduce", "meaning": "giảm", "example": "We must reduce waste every day."})
    assert manual.status_code == 201 and model.calls == calls_before  # nhập tay: không gọi model
    bad = client.post("/api/srs/cards", json={
        "word": "impact", "meaning": "tác động", "example": "Nothing to see here at all."})
    assert bad.status_code == 400
    assert client.get("/api/srs/stats").json()["due"] == 2
    step = client.get("/api/srs/review/next").json()
    question = step["question"]
    assert not step["done"] and "answer" not in question and "_____" in question["prompt"]
    result = client.post("/api/srs/review", json={
        "card_id": question["card_id"], "kind": "fill", "answer": "zzz"}).json()
    assert result["label"] == "wrong" and result["remaining"] == 1
    assert result["card"]["interval"] == 1 and result["card"]["repetitions"] == 0  # hẹn mai
    assert client.post("/api/srs/review", json={
        "card_id": question["card_id"], "kind": "use", "answer": "x"}).status_code == 400
    assert client.get("/api/srs/stats", params={"learner_id": "other"}).json()["total"] == 0
    assert client.get("/api/srs/review/next", params={"learner_id": "bad id!"}).status_code == 400
    assert client.get("/api/srs/cards").status_code == 200
    card_id = client.get("/api/srs/cards").json()[0]["card_id"]
    assert client.delete(f"/api/srs/cards/{card_id}").status_code == 204
    assert client.delete(f"/api/srs/cards/{card_id}").status_code == 404


def test_http_model_not_configured(tmp_path):
    service, now = make_service(tmp_path)

    def no_key():
        raise ValueError("Thiếu OPENAI_API_KEY trong .env của dự án.")

    app = create_app(lambda: service, service.store, tmp_path / "t", lambda: now[0],
                     allowed_hosts=["testserver"], srs_store=SrsStore(tmp_path / "s.sqlite3"),
                     srs_model_factory=no_key)
    response = TestClient(app).post("/api/srs/cards", json={"word": "mitigate"})
    assert response.status_code == 503 and "OPENAI_API_KEY" in response.json()["detail"]
