import copy
import json

import pytest

from agent.graph import MAX_MODEL_CALLS, AgentError
from agent.trace import Trace
from agent.writing.models import WritingDraft
from agent.writing.tools import WritingToolset
from agent.writing.vector_store import VectorStore
from evals import writing_essays as essays
from evals.writing_fixtures import (
    HashedBagOfWordsEmbedder,
    ScriptedWritingModel,
    action,
    make_writing_service,
    sample_draft,
    synthetic_chunks,
)

CRITERIA = ("task_response", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy")


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def toolset(tmp_path, task="task2"):
    embedder = HashedBagOfWordsEmbedder()
    chunks = synthetic_chunks()
    store = VectorStore(tmp_path / "i.sqlite3")
    store.replace_all(chunks, embedder.embed_passages([c["text"] for c in chunks]),
                      embedder.name, embedder.dim, version="testonly")
    return WritingToolset(task, store, embedder)


def test_tool_rejections(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    with pytest.raises(ValueError, match="not allowed"):
        tools.execute("shell", {"cmd": "x"}, trace)
    with pytest.raises(ValueError, match="writing_task2"):
        tools.execute("retrieve_descriptors", {"test_part": "writing_task1", "requests": [
            {"criterion": "coherence_cohesion", "query": "q"}]}, trace)
    with pytest.raises(ValueError, match="không hợp lệ"):  # task1-only criterion on a task2 essay
        tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
            {"criterion": "task_achievement", "query": "q"}]}, trace)
    with pytest.raises(ValueError):
        tools.execute("compute_band", {"bands": [6, 6, 6]}, trace)
    with pytest.raises(ValueError):
        tools.execute("load_skill", {"name": "speaking-examiner"}, trace)
    assert not tools.retrieved and not tools.skill_loaded


def test_retrieve_trace_logs_no_query_text(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    secret = "SECRET ESSAY SENTENCE about peer feedback"
    tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
        {"criterion": "task_response", "query": secret}]}, trace)
    assert secret not in trace.path.read_text(encoding="utf-8")
    assert all(c["test_part"] == "writing_task2" for c in tools.retrieved.values())


def prepared_tools(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    tools.execute("load_skill", {"name": "writing-assessment"}, trace)
    tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
        {"criterion": name, "query": "q", "band": 6} for name in CRITERIA]}, trace)
    tools.execute("compute_band", {"bands": [6, 6, 6, 6]}, trace)
    data = sample_draft()
    for criterion in data["criteria"]:
        criterion["descriptor_refs"] = [next(
            cid for cid, c in tools.retrieved.items() if c["criterion"] == criterion["criterion"])]
        criterion["evidence"] = [{"quote": "abc def"}]
    data["corrections"][0]["original"] = "abc"
    return tools, data


def test_validate_draft_accepts_good_and_rejects_each_violation(tmp_path):
    tools, data = prepared_tools(tmp_path)
    essay = "abc def ghi"
    tools.validate_draft(WritingDraft.model_validate(data), essay)

    def broken(change):
        bad = copy.deepcopy(data)
        change(bad)
        return WritingDraft.model_validate(bad)

    cases = [
        (lambda d: d["criteria"][0]["evidence"][0].update(quote="xyz not here"), "exact substring"),
        (lambda d: d["criteria"][0].update(descriptor_refs=["writing:task2:task_response:1:zz"]),
         "returned by"),
        (lambda d: d["criteria"][0].update(
            descriptor_refs=d["criteria"][1]["descriptor_refs"]), "returned by"),
        (lambda d: d["criteria"][0].update(band=7), "compute_band"),
        (lambda d: d["corrections"][0].update(original="zzz"), "correction.original"),
        (lambda d: d["criteria"][0].update(criterion="task_achievement"), "exactly these four"),
    ]
    for change, message in cases:
        with pytest.raises(ValueError, match=message):
            tools.validate_draft(broken(change), essay)
    tools.skill_loaded = False
    with pytest.raises(ValueError, match="load_skill"):
        tools.validate_draft(WritingDraft.model_validate(data), essay)


@pytest.mark.parametrize("corrupt", ["evidence", "descriptor", "arithmetic", "bad_json",
                                     "unknown_tool", "wrong_test_part"])
def test_corrupted_model_ends_in_agent_error_with_attempt_kept(tmp_path, corrupt):
    model = ScriptedWritingModel(corrupt)
    service, _ = make_writing_service(tmp_path, model)
    with pytest.raises(AgentError, match="2 lần sửa"):
        service.assess(essays.T1_ITEM, essays.NORMAL_T1)
    assert model.calls <= MAX_MODEL_CALLS
    ((attempt, _),) = service.store.list()
    assert attempt.status == "failed" and attempt.assessment is None


def test_model_call_limit_is_ten(tmp_path):
    class Endless(ScriptedWritingModel):
        def complete(self, messages, trace):
            self.calls += 1
            return action("load_skill", name="writing-assessment")

    model = Endless()
    service, _ = make_writing_service(tmp_path, model)
    with pytest.raises(AgentError, match="10 lần"):
        service.assess(essays.T2_ITEM, essays.NORMAL_T2)
    assert model.calls == MAX_MODEL_CALLS


def test_final_before_skill_is_repaired(tmp_path):
    class FinalFirst(ScriptedWritingModel):
        def complete(self, messages, trace):
            if self.calls == 0:
                self.calls += 1
                return json.dumps({"type": "final", "result": sample_draft()})
            return super().complete(messages, trace)

    service, _ = make_writing_service(tmp_path, FinalFirst())
    assert service.assess(essays.T2_ITEM, essays.NORMAL_T2).status == "completed"


def broken_draft(data, change):
    bad = copy.deepcopy(data)
    change(bad)
    return WritingDraft.model_validate(bad)


@pytest.mark.parametrize("change,message", [
    (lambda d: d["criteria"][0].update(evidence=[{"quote": "abc"}, {"quote": "abc"}]), "distinct"),
    (lambda d: d["criteria"][0].update(
        descriptor_refs=d["criteria"][0]["descriptor_refs"] * 2), "distinct"),
    (lambda d: d["criteria"][0].update(evidence=[{"quote": ", a"}]), "at least 3 non-space"),
    (lambda d: d["criteria"][0].update(evidence=[{"quote": "123"}]), "at least 3 non-space"),
    (lambda d: d["corrections"][0].update(original=" b "), "at least 3 non-space"),
    (lambda d: d["corrections"].append(dict(d["corrections"][0])), "distinct"),
])
def test_evidence_quality_rules(tmp_path, change, message):
    tools, data = prepared_tools(tmp_path)
    essay = "abc def ghi, a 123"
    with pytest.raises(ValueError, match=message):
        tools.validate_draft(broken_draft(data, change), essay)


def test_same_original_with_a_different_suggestion_is_allowed(tmp_path):
    tools, data = prepared_tools(tmp_path)
    data["corrections"].append({**data["corrections"][0], "suggestion": "other"})
    tools.validate_draft(WritingDraft.model_validate(data), "abc def ghi")


def test_quote_is_realigned_to_the_essay_span_when_only_typography_differs(tmp_path):
    tools, data = prepared_tools(tmp_path)
    essay = "It’s a “nice” result – really good. abc def."
    data["criteria"][0]["evidence"] = [{"quote": "It's a \"nice\" result - really good"}]
    data["criteria"][1]["evidence"] = [{"quote": "abc def"}]
    data["corrections"][0]["original"] = "It's a"
    draft = WritingDraft.model_validate(data)
    tools.validate_draft(draft, essay)
    assert draft.criteria[0].evidence[0].quote == "It’s a “nice” result – really good"
    assert draft.corrections[0].original == "It’s a"
    assert draft.criteria[0].evidence[0].quote in essay  # stored quote stays verbatim


def test_ambiguous_or_missing_typography_match_is_rejected(tmp_path):
    tools, data = prepared_tools(tmp_path)
    essay = "Don’t stop. Don‘t stop. abc def."  # the folded quote matches two spans
    data["criteria"][0]["evidence"] = [{"quote": "Don't stop"}]
    with pytest.raises(ValueError, match="exact substring"):
        tools.validate_draft(WritingDraft.model_validate(data), essay)
    data["criteria"][0]["evidence"] = [{"quote": "Never said this"}]
    with pytest.raises(ValueError, match="exact substring"):
        tools.validate_draft(WritingDraft.model_validate(data), "abc def")


def test_repair_reason_names_the_quote_that_is_not_in_the_essay(tmp_path):
    # Live models resend the same draft when the reason does not say which quote failed.
    tools, data = prepared_tools(tmp_path)
    data["criteria"][1]["evidence"] = [{"quote": "encourage confidence"}]
    with pytest.raises(ValueError, match="Not found in the essay: 'encourage confidence'"):
        tools.validate_draft(WritingDraft.model_validate(data), "It encourages confidence. abc def.")
