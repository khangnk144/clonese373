"""PanelService orchestration with fake agents (no LangGraph needed)."""

import json

import pytest

from agent.panel.independence import IndependenceViolation
from agent.panel.storage import RunNotFound
from evals import writing_essays as essays
from tests.panel_support import FakeModel, make_service, moderator_json

ESSAY = "Students learn well in groups. Teachers explain new ideas clearly. Peer work helps."


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


class JsonModerator(FakeModel):
    def __init__(self, *texts):
        super().__init__("moderator-model")
        self.texts, self.calls = list(texts), 0

    def complete(self, messages, trace, schema=None, prompt_version=None):
        self.calls += 1
        super().complete(messages, trace)
        return self.texts.pop(0)


def specs(a, b, rel_a="on_topic", rel_b="on_topic"):
    return {"bands": a, "relevance": rel_a}, {"bands": b, "relevance": rel_b}


def rows(tmp_path, run):
    path = tmp_path / "traces" / f"{run.run_id}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_consensus_never_calls_the_moderator(tmp_path):
    moderator = JsonModerator()
    seen = []
    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6)), moderator=moderator,
                           on_result=seen.append)
    run = service.run(essays.T2_ITEM, ESSAY)
    result = run.result
    assert run.status == result.status == "consensus" and moderator.calls == 0
    assert result.final_overall == 6.0 and not result.moderator_called
    assert result.cost.per_call.keys() == {"examiner_a", "examiner_b"}
    assert result.cost.calls == 2 and result.cost.prompt_tokens == 200
    assert result.cost.estimated_usd == pytest.approx(0.002)
    assert [r.run_id for r in seen] == [run.run_id] and not seen[0].needs_teacher_review
    events = [r["event"] for r in rows(tmp_path, run)]
    assert events[0] == "panel_started" and events[-1] == "panel_final"
    assert "moderator_started" not in events
    assert service.store.get(run.run_id).result.final_overall == 6.0


def test_over_threshold_calls_moderator_once_and_uses_its_bands(tmp_path):
    moderator = JsonModerator(moderator_json((6.5, 6.5, 6.5, 6.5)).model_dump_json())
    service = make_service(tmp_path, *specs((7, 7, 7, 7), (6, 6, 6, 6)), moderator=moderator)
    result = service.run(essays.T2_ITEM, ESSAY).result
    assert result.status == "moderated" and moderator.calls == 1
    assert result.final_overall == 6.5 and result.final_source == "moderator"
    assert result.moderator.citations and result.cost.per_call["moderator"].calls == 1


def test_moderator_invalid_after_repairs_escalates(tmp_path):
    moderator = JsonModerator("bad", "bad", "bad")
    seen = []
    service = make_service(tmp_path, *specs((7, 7, 7, 7), (6, 6, 6, 6)), moderator=moderator,
                           on_result=seen.append)
    result = service.run(essays.T2_ITEM, ESSAY).result
    assert result.status == "escalated_to_teacher" and moderator.calls == 3
    assert result.escalation.code == "moderator_invalid" and result.final_bands is None
    assert result.provisional.examiner_a["overall_band"] == 7.0
    assert result.provisional.moderator is None and seen[0].needs_teacher_review


def test_off_topic_disagreement_escalates_even_without_a_score_gap(tmp_path):
    moderator = JsonModerator()
    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6), "off_topic", "on_topic"),
                           moderator=moderator)
    result = service.run(essays.T2_ITEM, ESSAY).result
    assert result.status == "escalated_to_teacher" and moderator.calls == 0
    assert result.escalation.code == "off_topic_disagreement"
    assert not result.moderator_called and result.final_overall is None


def test_owner_hook_runs_before_the_model_and_parallel_mode_works(tmp_path):
    order = []
    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6)),
                           owner_hook=lambda run_id: order.append(("owner", run_id)))
    service.parallel = True
    run = service.run(essays.T2_ITEM, ESSAY)
    assert order == [("owner", run.run_id)] and run.status == "consensus"


def test_on_result_failure_does_not_lose_the_run(tmp_path):
    def boom(result):
        raise RuntimeError("db down")

    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6)), on_result=boom)
    run = service.run(essays.T2_ITEM, ESSAY)
    assert run.status == "consensus"
    assert "on_result_failed" in [r["event"] for r in rows(tmp_path, run)]


def test_examiner_failure_saves_a_failed_run_and_raises(tmp_path):
    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6)))
    original = service.agent_factory

    def factory(examiner_id, model):
        agent = original(examiner_id, model)
        if examiner_id == "B":
            agent.run = lambda *a: (_ for _ in ()).throw(RuntimeError("Synthetic timeout"))
        return agent

    service.agent_factory = factory
    seen = []
    service.on_result = seen.append
    with pytest.raises(RuntimeError):
        service.run(essays.T2_ITEM, ESSAY)
    (saved, _), = service.store.list()
    assert saved.status == "failed" and "Synthetic timeout" in saved.error
    assert saved.result.status == "failed" and saved.result.final_overall is None
    assert seen == []


def test_leaky_input_is_caught_by_the_runtime_assertion(tmp_path):
    leak = "Nhận xét riêng của giám khảo A về task_response."
    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6)), leak_into_b=leak)
    with pytest.raises(IndependenceViolation):
        service.run(essays.T2_ITEM, ESSAY)
    (saved, _), = service.store.list()
    assert saved.status == "failed"


def test_bad_input_creates_nothing(tmp_path):
    service = make_service(tmp_path, *specs((6, 6, 6, 6), (6, 6, 6, 6)))
    for item, essay in ((essays.T2_ITEM, "   "), ("nope", "An essay.")):
        with pytest.raises(ValueError):
            service.run(item, essay)
    assert service.store.list() == []
    with pytest.raises(RunNotFound):
        service.store.get("0" * 32)


def test_trace_has_no_free_text(tmp_path):
    service = make_service(tmp_path, *specs((7, 7, 7, 7), (6, 6, 6, 6)),
                           moderator=JsonModerator(moderator_json((6.5,) * 4).model_dump_json()))
    run = service.run(essays.T2_ITEM, ESSAY)
    text = (tmp_path / "traces").glob("*.jsonl")
    blob = "".join(p.read_text(encoding="utf-8") for p in text)
    assert "Students learn well" not in blob and "riêng của giám khảo" not in blob
    assert run.result.moderator.rationale not in blob
