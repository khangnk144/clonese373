import json

import pytest

from agent.graph import AgentError
from agent.provider import ModelError
from agent.writing.service import WritingService
from agent.writing.storage import WritingStore
from evals import writing_essays as essays
from evals.writing_fixtures import (
    ScriptedWritingModel,
    make_writing_service,
    trace_text,
)


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def words(count):
    return " ".join(["university"] * count)


@pytest.mark.parametrize("item,essay", [
    (essays.T2_ITEM, ""), (essays.T2_ITEM, "   \n"), (essays.T2_ITEM, "a" * 12001),
    (essays.T2_ITEM, None), ("no-such-item", "An essay."),
])
def test_invalid_input_is_rejected_before_anything_is_saved(tmp_path, item, essay):
    model = ScriptedWritingModel()
    service, _ = make_writing_service(tmp_path, model)
    with pytest.raises(ValueError):
        service.assess(item, essay)
    assert service.store.list() == [] and model.calls == 0


def test_attempt_is_saved_before_the_model_call(tmp_path):
    seen = {}

    class Inspecting(ScriptedWritingModel):
        def complete(self, messages, trace):
            ((attempt, _),) = service.store.list()
            seen.update(status=attempt.status, essay=attempt.essay, checks=attempt.checks)
            return super().complete(messages, trace)

    service, _ = make_writing_service(tmp_path, Inspecting())
    service.assess(essays.T2_ITEM, essays.NORMAL_T2)
    assert seen["status"] == "pending" and seen["essay"] == essays.NORMAL_T2
    assert seen["checks"]["word_count"] > 250


def test_completed_result_carries_provenance_and_versions(tmp_path):
    service, _ = make_writing_service(tmp_path)
    attempt = service.assess(essays.T1_ITEM, "  " + essays.NORMAL_T1 + "\n")
    result = attempt.assessment
    assert attempt.essay == essays.NORMAL_T1 and result["essay"] == essays.NORMAL_T1
    assert result["run_id"] == attempt.run_ids[-1] and result["descriptor_version"] == "testonly"
    assert result["prompt_version"].startswith("writing-")
    assert result["bank_provenance"] == {
        "item_id": essays.T1_ITEM, "version": attempt.bank_version, "source": "llm_generated",
        "verification": "pending_human_review"}
    assert result["disclaimer"].startswith("Điểm ước lượng")
    assert [c["criterion"] for c in result["criteria"]][0] == "task_achievement"
    assert service.store.get(attempt.attempt_id).assessment == result


@pytest.mark.parametrize("task,item,count,flagged", [
    ("task1", essays.T1_ITEM, 149, True), ("task1", essays.T1_ITEM, 150, False),
    ("task2", essays.T2_ITEM, 249, True), ("task2", essays.T2_ITEM, 250, False),
])
def test_under_length_boundary(tmp_path, task, item, count, flagged):
    service, _ = make_writing_service(tmp_path)
    flags = service.assess(item, words(count)).assessment["flags"]
    assert ("under_length" in flags) is flagged


def test_model_off_topic_judgement_caps_task_response_even_when_code_disagrees(tmp_path):
    service, _ = make_writing_service(
        tmp_path, ScriptedWritingModel(bands=(8, 7, 7, 7), task_relevance="off_topic"))
    result = service.assess(essays.T2_ITEM, essays.NORMAL_T2).assessment
    assert "off_topic" in result["flags"] and result["relevance"]["off_topic"]
    bands = {c["criterion"]: c["band"] for c in result["criteria"]}
    assert bands["task_response"] == 5 and bands["coherence_cohesion"] == 7
    assert "bị giới hạn tối đa 5" in next(
        c["comment"] for c in result["criteria"] if c["criterion"] == "task_response")
    (capped,) = [json.loads(line) for p in (tmp_path / "traces").glob("*.jsonl")
                 for line in p.read_text(encoding="utf-8").splitlines() if "band_capped" in line]
    assert (capped["level"], capped["code_off_topic"], capped["model_task_relevance"]) == (
        "suspected", False, "off_topic")
    assert result["relevance"]["off_topic_level"] == "suspected"


def test_code_off_topic_caps_even_when_model_says_on_topic(tmp_path):
    service, _ = make_writing_service(tmp_path, ScriptedWritingModel(bands=(9, 6, 6, 6)))
    result = service.assess(essays.T2_ITEM, essays.OFF_TOPIC_T2).assessment
    assert result["criteria"][0]["band"] == 5 and result["overall_band"] == 6.0
    assert result["relevance"]["off_topic_level"] == "suspected"
    assert result["relevance"]["code_off_topic"] and '"level": "suspected"' in trace_text(tmp_path)


def test_cap_never_raises_a_low_band_and_partial_relevance_is_not_capped(tmp_path):
    service, _ = make_writing_service(tmp_path / "a", ScriptedWritingModel(
        bands=(3, 6, 6, 6), task_relevance="off_topic"))
    assert service.assess(essays.T2_ITEM, essays.NORMAL_T2).assessment["criteria"][0]["band"] == 3
    service, _ = make_writing_service(tmp_path / "b", ScriptedWritingModel(
        bands=(8, 6, 6, 6), task_relevance="partially_off_topic"))
    result = service.assess(essays.T2_ITEM, essays.NORMAL_T2).assessment
    assert result["criteria"][0]["band"] == 8 and "off_topic" not in result["flags"]


def test_plagiarism_is_per_task_and_corpus_may_be_absent(tmp_path):
    service, _ = make_writing_service(tmp_path / "a")
    # a Task 2 sample copied into a Task 1 attempt must not match the Task 2 corpus document
    result = service.assess(essays.T1_ITEM, essays.COPY_T2).assessment
    assert result["plagiarism"]["score"] == 0 and "possible_plagiarism" not in result["flags"]
    service, _ = make_writing_service(tmp_path / "b", corpus=False)
    result = service.assess(essays.T2_ITEM, essays.COPY_T2).assessment
    assert result["plagiarism"]["corpus_available"] is False
    assert "possible_plagiarism" not in result["flags"]


def test_malformed_corpus_fails_the_attempt_and_keeps_it(tmp_path):
    service, _ = make_writing_service(tmp_path)
    (tmp_path / "corpus.json").write_text('{"not": "a list"}', encoding="utf-8")
    with pytest.raises(ValueError, match="sai định dạng"):
        service.assess(essays.T2_ITEM, essays.NORMAL_T2)
    ((attempt, _),) = service.store.list()
    assert attempt.status == "failed" and attempt.checks is None and "sai định dạng" in attempt.error
    (tmp_path / "corpus.json").write_text("[]", encoding="utf-8")
    assert service.retry(attempt.attempt_id).status == "completed"  # checks run on retry


def test_missing_index_fails_before_any_model_call(tmp_path):
    model = ScriptedWritingModel()
    service, _ = make_writing_service(tmp_path, model)
    (tmp_path / "index.sqlite3").unlink()
    with pytest.raises(RuntimeError, match="bootstrap_writing_descriptors"):
        service.assess(essays.T2_ITEM, essays.NORMAL_T2)
    assert model.calls == 0
    ((attempt, _),) = service.store.list()
    assert attempt.status == "failed" and "dựng lại" in attempt.error


def test_failure_keeps_attempt_and_retry_reruns_only_the_assessment(tmp_path):
    class FailsOnce(ScriptedWritingModel):
        def complete(self, messages, trace):
            if not self.calls:
                self.calls += 1
                raise ModelError("Synthetic timeout")
            return super().complete(messages, trace)

    service, _ = make_writing_service(tmp_path, FailsOnce())
    with pytest.raises(ModelError):
        service.assess(essays.T2_ITEM, essays.NORMAL_T2)
    ((failed, _),) = service.store.list()
    assert failed.status == "failed" and failed.error == "Synthetic timeout"
    assert failed.essay == essays.NORMAL_T2 and failed.checks["word_count"] > 250
    finished = service.retry(failed.attempt_id)
    assert finished.status == "completed" and finished.error is None
    assert finished.run_ids[0] == failed.run_ids[0] and len(finished.run_ids) == 2
    assert finished.assessment["run_id"] == finished.run_ids[1]
    with pytest.raises(ValueError, match="đã được chấm"):
        service.retry(failed.attempt_id)
    with pytest.raises(ValueError, match="Không tìm thấy"):
        service.retry("missing")


def test_agent_failure_trace_has_no_essay_text(tmp_path):
    service, _ = make_writing_service(tmp_path, ScriptedWritingModel("evidence"))
    with pytest.raises(AgentError):
        service.assess(essays.T1_ITEM, essays.NORMAL_T1)
    text = trace_text(tmp_path)
    assert '"run_failed"' in text and '"schema_repair"' in text
    assert all(sentence not in text for sentence in essays.NORMAL_T1.split(". "))
    assert "THIS QUOTE DOES NOT EXIST" not in text


def test_default_embedder_is_lazy(tmp_path):
    service = WritingService(ScriptedWritingModel(), WritingStore(tmp_path / "w.sqlite3"),
                             tmp_path / "i.sqlite3", trace_dir=tmp_path / "t")
    assert service.embedder._model is None  # constructing the service never loads the model
