"""Two-tier off-topic caps: suspected = TA/TR <= 5; confirmed = descriptor caps + cap descriptors."""

import json

import pytest

from agent.writing.off_topic_caps import off_topic_level
from evals import writing_essays as essays
from evals.writing_fixtures import ScriptedWritingModel, action, make_writing_service


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def trace_events(directory):
    return [json.loads(line) for p in (directory / "traces").glob("*.jsonl")
            for line in p.read_text(encoding="utf-8").splitlines()]


def code_retrievals(directory):
    return [e for e in trace_events(directory) if e["event"] == "tool_completed"
            and e["tool"] == "retrieve_descriptors" and e["arguments"].get("caller") == "code"]


@pytest.mark.parametrize("code,model,level", [
    (False, "on_topic", "none"), (False, "partially_off_topic", "none"),
    (True, "on_topic", "suspected"), (True, "partially_off_topic", "suspected"),
    (False, "off_topic", "suspected"), (True, "off_topic", "confirmed"),
])
def test_level_from_the_two_separate_signals(code, model, level):
    assert off_topic_level(code, model) == level


def confirmed_run(tmp_path, bands):
    service, _ = make_writing_service(
        tmp_path, ScriptedWritingModel(bands=bands, task_relevance="off_topic"))
    return service.assess(essays.T2_ITEM, essays.OFF_TOPIC_T2).assessment


def test_confirmed_caps_follow_the_descriptors_and_leave_gra_alone(tmp_path):
    result = confirmed_run(tmp_path, (8, 9, 9, 7))
    by_name = {c["criterion"]: c for c in result["criteria"]}
    assert {n: c["band"] for n, c in by_name.items()} == {
        "task_response": 2, "coherence_cohesion": 2, "lexical_resource": 4,
        "grammatical_range_accuracy": 7}
    assert result["overall_band"] == 4.0  # (2 + 2 + 4 + 7) / 4 = 3.75 -> 4.0
    relevance = result["relevance"]
    assert (relevance["code_off_topic"], relevance["model_task_relevance"],
            relevance["off_topic_level"]) == (True, "off_topic", "confirmed")
    for name, cap in (("task_response", 2), ("coherence_cohesion", 2), ("lexical_resource", 4)):
        assert f"writing:task2:{name}:{cap}:testonly" in by_name[name]["descriptor_refs"]
        assert f"giới hạn tối đa {cap}" in by_name[name]["comment"]
    gra = by_name["grammatical_range_accuracy"]
    assert len(gra["descriptor_refs"]) == 1 and "giới hạn" not in gra["comment"]


def test_cap_retrieval_is_traced_as_metadata_and_marked_as_code(tmp_path):
    confirmed_run(tmp_path, (8, 9, 9, 7))
    (capped,) = [e for e in trace_events(tmp_path) if e["event"] == "band_capped"]
    assert capped["level"] == "confirmed" and capped["criteria"] == [
        {"criterion": "task_response", "original_band": 8, "capped_band": 2},
        {"criterion": "coherence_cohesion", "original_band": 9, "capped_band": 2},
        {"criterion": "lexical_resource", "original_band": 9, "capped_band": 4}]
    assert [list(e["result"]["chunk_ids"]) for e in code_retrievals(tmp_path)] == [
        ["task_response"], ["coherence_cohesion"], ["lexical_resource"]]


def test_a_band_already_within_the_cap_is_not_touched_or_cited(tmp_path):
    result = confirmed_run(tmp_path, (1, 2, 3, 9))
    assert [c["band"] for c in result["criteria"]] == [1, 2, 3, 9]
    assert all(len(c["descriptor_refs"]) == 1 for c in result["criteria"])
    assert not [e for e in trace_events(tmp_path) if e["event"] == "band_capped"]
    assert not code_retrievals(tmp_path)


def test_suspected_keeps_the_ta_tr_5_cap_without_a_descriptor_citation(tmp_path):
    service, _ = make_writing_service(tmp_path, ScriptedWritingModel(bands=(8, 8, 8, 8)))
    result = service.assess(essays.T2_ITEM, essays.OFF_TOPIC_T2).assessment  # code signal only
    assert result["relevance"]["off_topic_level"] == "suspected"
    bands = {c["criterion"]: c for c in result["criteria"]}
    assert bands["task_response"]["band"] == 5 and bands["coherence_cohesion"]["band"] == 8
    assert len(bands["task_response"]["descriptor_refs"]) == 1
    assert not code_retrievals(tmp_path)


class CitingModel(ScriptedWritingModel):
    """TEST ONLY: makes a follow-up band 2 retrieve for task_response, then
    cites chunks of the first call plus (optionally) the cap-band chunk itself."""

    def __init__(self, cite_cap_chunk=False, **kwargs):
        super().__init__(**kwargs)
        self.cite_cap_chunk = cite_cap_chunk

    def observations(self, messages):
        return [json.loads(m["content"]) for m in messages[2:]
                if m["role"] == "user" and m["content"].startswith('{"tool_observation"')]

    def complete(self, messages, trace):
        seen = self.observations(messages)
        used = [o["tool_observation"] for o in seen]
        retrievals = [o for o in seen if o["tool_observation"] == "retrieve_descriptors"]
        if len(retrievals) == 1 and "compute_band" not in used:
            self.calls += 1
            return action("retrieve_descriptors", test_part="writing_task2", k=3, requests=[
                {"criterion": "task_response", "query": "follow-up", "band": 2}])
        out = super().complete(messages, trace)
        message = json.loads(out)
        if message["type"] != "final":
            return out
        first = {r["criterion"]: [c["chunk_id"] for c in r["chunks"]]
                 for r in retrievals[0]["result"]["results"]}
        chunks = retrievals[1]["result"]["results"][0]["chunks"]
        other = [c["chunk_id"] for c in chunks if c["band"] != 2]
        refs = first["task_response"][:3] + other[:1]  # 4 refs, the model's maximum
        if self.cite_cap_chunk:
            refs = ["writing:task2:task_response:2:testonly"]
        message["result"]["criteria"][0]["descriptor_refs"] = refs
        return json.dumps(message)


def test_a_follow_up_retrieve_is_allowed_and_four_refs_plus_the_cap_chunk_make_five(tmp_path):
    model = CitingModel(bands=(8, 8, 8, 8), task_relevance="off_topic")
    service, _ = make_writing_service(tmp_path, model)
    result = service.assess(essays.T2_ITEM, essays.OFF_TOPIC_T2).assessment
    refs = result["criteria"][0]["descriptor_refs"]
    assert len(refs) == 5 and refs[-1] == "writing:task2:task_response:2:testonly"
    assert len(set(refs)) == 5 and model.calls == 5  # skill, retrieve, follow-up, compute, final


def test_a_cap_chunk_the_model_already_cites_is_not_added_twice(tmp_path):
    model = CitingModel(cite_cap_chunk=True, bands=(8, 8, 8, 8), task_relevance="off_topic")
    service, _ = make_writing_service(tmp_path, model)
    result = service.assess(essays.T2_ITEM, essays.OFF_TOPIC_T2).assessment
    assert result["criteria"][0]["descriptor_refs"] == ["writing:task2:task_response:2:testonly"]


def test_the_model_never_sees_the_code_off_topic_verdict(tmp_path):
    seen = []

    class Spy(ScriptedWritingModel):
        def complete(self, messages, trace):
            seen.append(messages[1]["content"])
            return super().complete(messages, trace)

    service, _ = make_writing_service(tmp_path, Spy())
    attempt = service.assess(essays.T2_ITEM, essays.OFF_TOPIC_T2)
    assert "off_topic" in attempt.assessment["flags"]  # the code did flag it...
    data = json.loads(seen[0].split("\n", 1)[1])
    assert "off_topic" not in data["flags_found_by_code"]  # ...but the model was not told
    assert "off_topic" not in json.dumps({k: v for k, v in data.items() if k != "essay"})
    assert not any(k in data for k in ("relevance", "off_topic_level", "similarity"))
