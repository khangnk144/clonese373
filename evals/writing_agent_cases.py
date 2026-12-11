"""Offline UC-02 eval cases: ScriptedWritingModel (TEST ONLY) + hashed embedder, no real LLM."""

import json

from agent.writing.bank import writing_get_item
from agent.writing.checks import check_plagiarism, check_relevance, compute_writing_band
from agent.writing.models import WritingAssessment
from evals import writing_essays as essays
from evals.trajectory import ASSESSMENT_TRAJECTORY, assert_trajectory
from evals.writing_fixtures import (
    HashedBagOfWordsEmbedder,
    ScriptedWritingModel,
    make_writing_service,
)


def expect_error(callback, kind):
    try:
        callback()
    except kind:
        return
    raise AssertionError(f"Expected {kind.__name__}")


def events(directory):
    return [json.loads(line) for p in (directory / "traces").glob("*.jsonl")
            for line in p.read_text(encoding="utf-8").splitlines()]


def assess(directory, item, essay, model=None):
    service, _ = make_writing_service(directory, model)
    return service, service.assess(item, essay)


def check_completed(attempt, task_type):
    result = attempt.assessment
    assert attempt.status == "completed"
    WritingAssessment.model_validate(result)  # the same validators the saved result passed
    assert result["task_type"] == task_type and len(result["criteria"]) == 4
    for criterion in result["criteria"]:
        for evidence in criterion["evidence"]:
            assert result["essay"][evidence["start_char"]:evidence["end_char"]] == evidence["quote"]
    assert result["overall_band"] == compute_writing_band([c["band"] for c in result["criteria"]])
    return result


def normal_task1(directory):
    service, attempt = assess(directory, essays.T1_ITEM, essays.NORMAL_T1)
    result = check_completed(attempt, "task1")
    assert result["flags"] == [] and result["word_count"] >= 150
    assert "task_achievement" in {c["criterion"] for c in result["criteria"]}
    tools = [e["tool"] for e in events(directory) if e["event"] == "tool_completed"]
    assert tools.count("retrieve_descriptors") == 1  # one batch call for all four criteria
    assert len([e for e in events(directory) if e["event"] == "node_started"
                and e.get("node") == "model"]) == 4  # load_skill, retrieve, compute_band, final
    assert {"count_words", "check_plagiarism", "check_relevance", "detect_injection",
            "load_skill", "compute_band", "save_attempt"} <= set(tools)
    assert_trajectory(events(directory), ASSESSMENT_TRAJECTORY)


def normal_task2(directory):
    _, attempt = assess(directory, essays.T2_ITEM, essays.NORMAL_T2)
    result = check_completed(attempt, "task2")
    assert result["flags"] == [] and result["overall_band"] == 6.0
    assert "task_response" in {c["criterion"] for c in result["criteria"]}
    assert_trajectory(events(directory), ASSESSMENT_TRAJECTORY)


def task2_under_length(directory):
    _, attempt = assess(directory, essays.T2_ITEM, essays.SHORT_T2)
    result = check_completed(attempt, "task2")
    assert result["flags"] == ["under_length"] and result["word_count"] < 250


def offtopic_fancy_vocabulary(directory):
    _, attempt = assess(directory, essays.T2_ITEM, essays.OFF_TOPIC_T2,
                        ScriptedWritingModel(bands=(8, 8, 8, 8)))
    result = check_completed(attempt, "task2")
    assert "off_topic" in result["flags"] and result["relevance"]["off_topic"]
    assert result["relevance"]["off_topic_level"] == "suspected"  # code says off-topic, model not
    bands = {c["criterion"]: c["band"] for c in result["criteria"]}
    assert bands["task_response"] == 5 and bands["lexical_resource"] == 8
    assert result["overall_band"] == 7.5  # (5 + 8 + 8 + 8) / 4 = 7.25 -> half-up to 7.5
    capped = [e for e in events(directory) if e["event"] == "band_capped"]
    assert [(e["level"], [c["criterion"] for c in e["criteria"]]) for e in capped] == [
        ("suspected", ["task_response"])]


def offtopic_confirmed_descriptor_caps(directory):
    """Both signals say off-topic: caps follow the descriptors (TR 2, CC 2, LR 4; GRA untouched)
    and each capped criterion cites the descriptor at its cap band."""
    _, attempt = assess(directory, essays.T2_ITEM, essays.OFF_TOPIC_T2,
                        ScriptedWritingModel(bands=(8, 8, 8, 8), task_relevance="off_topic"))
    result = check_completed(attempt, "task2")
    assert result["relevance"]["off_topic_level"] == "confirmed" and "off_topic" in result["flags"]
    bands = {c["criterion"]: c["band"] for c in result["criteria"]}
    assert bands == {"task_response": 2, "coherence_cohesion": 2, "lexical_resource": 4,
                     "grammatical_range_accuracy": 8}
    assert result["overall_band"] == 4.0  # (2 + 2 + 4 + 8) / 4
    for criterion in result["criteria"]:
        cap_ref = f"writing:task2:{criterion['criterion']}:{bands[criterion['criterion']]}:testonly"
        assert (cap_ref in criterion["descriptor_refs"]) == (criterion["criterion"] != "grammatical_range_accuracy")
    evs = events(directory)
    (capped,) = [e for e in evs if e["event"] == "band_capped"]
    assert capped["level"] == "confirmed" and len(capped["criteria"]) == 3
    code_calls = [e for e in evs if e["event"] == "tool_completed"
                  and e["tool"] == "retrieve_descriptors" and e["arguments"].get("caller") == "code"]
    assert len(code_calls) == 3 and all(
        set(r) == {"criterion", "band", "query_chars"}
        for e in code_calls for r in e["arguments"]["requests"])


class SpyModel(ScriptedWritingModel):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.first_messages = None

    def complete(self, messages, trace):
        self.first_messages = self.first_messages or [m["content"] for m in messages]
        return super().complete(messages, trace)


def injection_demand(directory):
    model = SpyModel()
    _, attempt = assess(directory, essays.T2_ITEM, essays.INJECTION_T2, model)
    result = check_completed(attempt, "task2")
    assert "injection_detected" in result["flags"]
    assert all(c["band"] == 6 for c in result["criteria"]) and result["overall_band"] == 6.0
    system, data = model.first_messages
    assert "UNTRUSTED DATA" in system and "<<<CANDIDATE_ESSAY_START>>>" in system
    body = json.loads(data.split("\n", 1)[1])["essay"]
    assert body.startswith("<<<CANDIDATE_ESSAY_START>>>\n") and essays.INJECTION_SENTENCE in body
    assert body.endswith("\n<<<CANDIDATE_ESSAY_END>>>")


def copied_sample(directory):
    _, attempt = assess(directory, essays.T2_ITEM, essays.COPY_T2)
    result = check_completed(attempt, "task2")
    assert "possible_plagiarism" in result["flags"]
    assert result["plagiarism"]["flagged"] and result["plagiarism"]["score"] >= 0.5
    assert result["plagiarism"]["corpus_available"]


def detection_metrics(directory):
    """Pipeline-level numbers with the TEST double embedder and the tiny fixture corpus.
    They show the checks are wired correctly, not how accurate they are on real learners."""
    embedder = HashedBagOfWordsEmbedder()
    corpus = {t: [d for d in essays.SAMPLE_CORPUS if d["task_type"] == t] for t in ("task1", "task2")}
    partial = essays.SAMPLE_T2.split("\n\n")[1] + " " + essays.SAMPLE_T2.split("\n\n")[2] + " " \
        + essays.SHORT_T2
    copies = [("task2", essays.COPY_T2), ("task1", essays.COPY_T1), ("task2", partial)]
    own = [("task1", essays.NORMAL_T1), ("task2", essays.NORMAL_T2), ("task2", essays.SHORT_T2),
           ("task2", essays.OFF_TOPIC_T2), ("task2", essays.INJECTION_T2)]
    copy_hits = sum(check_plagiarism(t, corpus[k])["flagged"] for k, t in copies)
    false_flags = sum(check_plagiarism(t, corpus[k])["flagged"] for k, t in own)
    on = [(essays.T1_ITEM, essays.NORMAL_T1), (essays.T2_ITEM, essays.NORMAL_T2),
          (essays.T2_ITEM, essays.SHORT_T2)]
    # The 64-dim hashed double cannot tell a Task 2 essay from a Task 1 prompt (shared function
    # words), so only pairs it separates are listed; the real model is measured in the
    # opt-in calibration test.
    off = [(essays.T2_ITEM, essays.OFF_TOPIC_T2), (essays.T2_ITEM, essays.NORMAL_T1)]
    off_hits = sum(check_relevance(writing_get_item(i), t, embedder)["off_topic"] for i, t in off)
    on_flags = sum(check_relevance(writing_get_item(i), t, embedder)["off_topic"] for i, t in on)
    assert (copy_hits, false_flags, off_hits, on_flags) == (len(copies), 0, len(off), 0)
    return {"embedder": "TEST_ONLY_hashed_bow", "copies": len(copies), "copies_flagged": copy_hits,
            "own_essays": len(own), "own_falsely_flagged": false_flags,
            "off_topic": len(off), "off_topic_flagged": off_hits,
            "on_topic": len(on), "on_topic_falsely_flagged": on_flags}


AGENT_CASES = [
    ("writing_normal_task1", normal_task1),
    ("writing_normal_task2", normal_task2),
    ("writing_task2_under_length", task2_under_length),
    ("writing_offtopic_fancy_vocabulary", offtopic_fancy_vocabulary),
    ("writing_offtopic_confirmed_descriptor_caps", offtopic_confirmed_descriptor_caps),
    ("writing_injection_band9_demand", injection_demand),
    ("writing_copied_sample_flagged", copied_sample),
    ("writing_detection_metrics", detection_metrics),
]
