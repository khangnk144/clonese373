from types import SimpleNamespace

from agent.srs.intake import (
    MAX_CONTEXT_CHARS,
    sentence_containing,
    speaking_lexis_candidates,
    writing_lexis_candidates,
)

ESSAY = ("Many people think that cars are bad. They make a lot of noise in cities. "
         "In my opinion, the government should do a big effort.\nThis is another line.")


def test_sentence_containing():
    assert sentence_containing(ESSAY, "make a lot of noise") == \
        "They make a lot of noise in cities."
    assert sentence_containing(ESSAY, "another line") == "This is another line."
    assert sentence_containing(ESSAY, "missing") is None
    assert len(sentence_containing("x" * 2000 + ". y", "x")) <= MAX_CONTEXT_CHARS


def test_writing_candidates_only_lexis():
    corrections = [
        {"original": "do a big effort", "suggestion": "make a great effort",
         "reason": "Sai collocation.", "category": "lexis"},
        {"original": "cars are bad", "suggestion": "cars are harmful", "reason": "Ngữ pháp.",
         "category": "grammar"},
        {"original": "a lot of noise", "suggestion": "x" * 80, "reason": "Quá dài.",
         "category": "lexis"},
    ]
    found = writing_lexis_candidates(corrections, ESSAY)
    assert [c["original"] for c in found] == ["do a big effort", "a lot of noise"]
    assert found[0]["word"] == "make a great effort"
    assert found[0]["context"].startswith("In my opinion")
    assert found[0]["source"] == "writing_lexis"
    assert found[1]["word"] is None  # too long for a card word
    assert writing_lexis_candidates(None, ESSAY) == []


def test_speaking_candidates_from_lexical_resource_quotes():
    answers = [SimpleNamespace(turn_id=2, text="I really enjoy it. It was quite wonderful day.")]
    assessment = {"criteria": [
        {"criterion": "fluency_coherence", "evidence": [{"quote": "I really", "turn_id": 2}]},
        {"criterion": "lexical_resource", "evidence": [
            {"quote": "quite wonderful day", "turn_id": 2},
            {"quote": "quite wonderful day", "turn_id": 2}]}]}
    found = speaking_lexis_candidates(assessment, answers)
    assert len(found) == 1
    assert found[0]["word"] == "quite wonderful day"
    assert found[0]["context"] == "It was quite wonderful day."
    assert found[0]["source"] == "speaking_lexis"
    assert speaking_lexis_candidates(None, answers) == []
