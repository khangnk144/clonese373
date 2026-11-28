"""Pure helpers for the UC-07 unit tests (no LangGraph, no FastAPI)."""

import json

from agent.config import DISCLAIMER  # noqa: F401  (re-exported for tests)
from agent.panel.models import ModeratorDraft
from agent.panel.service import PanelService
from agent.panel.storage import PanelStore
from agent.writing.checks import compute_writing_band
from agent.writing.models import CRITERIA_BY_TASK

ESSAY = ("Students learn well in groups. Teachers explain new ideas clearly. "
         "Peer feedback helps writers revise their work. Everyone benefits from discussion.")
CHECKS = {"word_count": 20, "min_words": 250, "flags": [],
          "plagiarism": {"score": 0.0, "threshold": 0.5, "flagged": False,
                         "corpus_available": True},
          "relevance": {"similarity": 0.5, "keyword_coverage": 0.5, "off_topic": False}}
ITEM = {"item_id": "x", "task_type": "task2", "prompt": "Discuss peer feedback."}


def make_assessment(bands, relevance="on_topic", tag="A", essay=ESSAY, flags=()):
    names = CRITERIA_BY_TASK["task2"]
    sentences = [s.strip() + "." for s in essay.split(".") if s.strip()]
    criteria = []
    for i, (name, band) in enumerate(zip(names, bands, strict=True)):
        quote = sentences[i % len(sentences)]
        start = essay.index(quote)
        criteria.append({
            "criterion": name, "band": band,
            "evidence": [{"quote": quote, "start_char": start, "end_char": start + len(quote)}],
            "descriptor_refs": [f"writing:task2:{name}:{band}:x"],
            "comment": f"Nhận xét riêng của giám khảo {tag} về {name}."})
    return {"task_type": "task2", "item_id": "x", "criteria": criteria, "flags": list(flags),
            "overall_band": compute_writing_band(list(bands)), "corrections": [],
            "relevance": {"model_task_relevance": relevance, "off_topic_level": "none"},
            "essay": essay, "prompt_version": "x"}


def moderator_json(bands, cite=("A", "task_response", 0), decision="resolved", reasons=None,
                   justification=None):
    names = CRITERIA_BY_TASK["task2"]
    criteria = [{"criterion": n, "band": b} for n, b in zip(names, bands, strict=False)]
    if justification:
        criteria[0]["out_of_range_justification"] = justification
    draft = {"criteria": criteria, "decision": decision,
             "cited_evidence": [{"examiner": cite[0], "criterion": cite[1],
                                 "evidence_index": cite[2]}] if cite else [],
             "rationale": "Xét dẫn chứng của cả hai giám khảo trong bài viết này.",
             "escalate_reason": reasons}
    return ModeratorDraft.model_validate(draft)


class FakeIndex:
    path = "fake"

    def ensure_compatible(self, name, dim):
        return {"version": "fake"}


class FakeEmbedder:
    name, dim = "fake", 1


class FakeModel:
    """Records inputs; returns a marker string and emits one model_completed event."""

    def __init__(self, name):
        self.name = name

    def complete(self, messages, trace, schema=None, prompt_version=None):
        trace.emit("model_completed", model=self.name, duration_ms=5, prompt_tokens=100,
                   completion_tokens=20, cost_usd=0.001)
        return "{}"


class FakeAgent:
    def __init__(self, examiner_id, model, spec, leak=None):
        self.id, self.model, self.spec, self.leak = examiner_id, model, spec, leak

    def initial_messages(self, item, essay, checks):
        return [{"role": "system", "content": f"role {self.id}"},
                {"role": "user", "content": "DATA " + json.dumps([essay, item["prompt"]])
                 + (self.leak or "")}]

    def run(self, item, essay, checks, trace):
        self.model.complete(self.initial_messages(item, essay, checks), trace)
        return self.spec


def make_service(tmp_path, spec_a, spec_b, moderator=None, on_result=None, leak_into_b=None,
                 **kwargs):
    """PanelService with fake agents; `spec_*` are dicts (bands, relevance)."""
    specs = {"A": spec_a, "B": spec_b}

    def agent_factory(examiner_id, model):
        leak = leak_into_b if examiner_id == "B" else None
        return FakeAgent(examiner_id, model, specs[examiner_id], leak)

    def assembler(attempt, draft, version, run_id, trace, store, embedder):
        tag = "A" if draft is specs["A"] else "B"
        return make_assessment(draft["bands"], draft.get("relevance", "on_topic"), tag,
                               attempt.essay)

    moderator = moderator or FakeModel("moderator")
    service = PanelService.from_models(
        FakeModel("model-a"), FakeModel("model-b"), moderator,
        store=PanelStore(tmp_path / "panel.sqlite3"), index_path=tmp_path / "idx.sqlite3",
        embedder=FakeEmbedder(), trace_dir=tmp_path / "traces", on_result=on_result,
        agent_factory=agent_factory, assembler=assembler, checks_runner=lambda *a: dict(CHECKS),
        parallel=False, **kwargs)
    service.index = FakeIndex()
    return service
