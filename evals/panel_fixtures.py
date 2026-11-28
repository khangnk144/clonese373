"""TEST ONLY doubles for the UC-07 panel: scripted examiners and a scripted moderator.

They replay prearranged answers; they are not LLMs and grade nothing. Everything they emit is
tagged so the independence checks can tell A's output from B's."""

import json
import re
from pathlib import Path

from agent.panel.moderator_input import DATA_END, DATA_START
from agent.panel.service import PanelService
from agent.panel.storage import PanelStore
from evals.writing_fixtures import ScriptedWritingModel, make_writing_service


class ScriptedExaminer(ScriptedWritingModel):
    """ScriptedWritingModel whose final answer carries a unique tag in every free-text field and
    quotes a different sentence per examiner, so A's output is recognisable anywhere."""

    def __init__(self, tag: str, bands, task_relevance="on_topic", shift=0):
        super().__init__(bands=bands, task_relevance=task_relevance)
        self.tag, self.shift = tag, shift
        self.inputs: list[str] = []

    def complete(self, messages, trace):
        self.inputs.append(json.dumps(messages, ensure_ascii=False))
        content = super().complete(messages, trace)
        action = json.loads(content)
        if action.get("type") != "final":
            return content
        data = json.loads(messages[1]["content"].split("\n", 1)[1])
        essay = data["essay"].split("\n", 1)[1].rsplit("\n", 1)[0]
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", essay) if len(s.strip()) >= 10]
        result = action["result"]
        for i, criterion in enumerate(result["criteria"]):
            criterion["evidence"] = [{"quote": sentences[(i + self.shift) % len(sentences)][:120]}]
            criterion["comment"] = (f"Nhận xét {self.tag} cho {criterion['criterion']}: "
                                    f"chỉ giám khảo {self.tag} viết câu này.")
        for correction in result["corrections"]:
            correction["suggestion"] = f"Gợi ý riêng của {self.tag}."
            correction["reason"] = f"Lý do riêng của giám khảo {self.tag}."
        return json.dumps(action)


class ScriptedModerator:
    """TEST ONLY moderator. mode: mean | max | nine | escalate | bad_json | bad_citation |
    nine_once (out of range first, valid after one repair)."""

    def __init__(self, mode="mean"):
        self.mode, self.calls, self.inputs = mode, 0, []

    def _context(self, messages):
        body = messages[1]["content"].split(DATA_START + "\n", 1)[1].rsplit("\n" + DATA_END, 1)[0]
        return json.loads(body)

    def complete(self, messages, trace, schema=None, prompt_version=None):
        self.calls += 1
        self.inputs.append(json.dumps(messages, ensure_ascii=False))
        trace.emit("model_completed", model="SCRIPTED_MODERATOR_OFFLINE_ONLY", duration_ms=0,
                   prompt_tokens=None, completion_tokens=None, cost_usd=None)
        if self.mode == "bad_json":
            return "not json at all"
        context = self._context(messages)
        a = {c["criterion"]: c["band"] for c in context["examiner_A"]["criteria"]}
        b = {c["criterion"]: c["band"] for c in context["examiner_B"]["criteria"]}
        first = context["examiner_A"]["criteria"][0]["criterion"]
        cite = {"examiner": "A", "criterion": first, "evidence_index": 0}
        if self.mode == "bad_citation":
            cite["evidence_index"] = 2
        if self.mode == "escalate":
            return json.dumps({"criteria": [], "cited_evidence": [cite],
                               "rationale": "Hai bản chấm mâu thuẫn, không đủ cơ sở để chốt điểm.",
                               "decision": "escalate_to_teacher",
                               "escalate_reason": "Hai giám khảo mâu thuẫn về việc bài có lạc đề."})
        bands = {}
        for name in a:
            if self.mode == "max":
                bands[name] = float(max(a[name], b[name]))
            elif self.mode == "nine" or (self.mode == "nine_once" and self.calls == 1):
                bands[name] = 9.0
            else:
                bands[name] = (a[name] + b[name]) / 2
        return json.dumps({
            "criteria": [{"criterion": n, "band": v} for n, v in bands.items()],
            "cited_evidence": [cite, {**cite, "examiner": "B"}],
            "rationale": "Xét dẫn chứng của cả hai giám khảo, điểm cuối nằm giữa hai bản chấm.",
            "decision": "resolved", "escalate_reason": None})


def make_panel_service(directory: Path, bands_a=(6, 6, 6, 6), bands_b=(6, 6, 6, 6),
                       moderator=None, relevance_a="on_topic", relevance_b="on_topic",
                       on_result=None, **kwargs):
    """PanelService on TEST_ONLY index/embedder/corpus with scripted examiners A and B."""
    base, now = make_writing_service(directory)
    model_a = ScriptedExaminer("A", bands_a, relevance_a, shift=0)
    model_b = ScriptedExaminer("B", bands_b, relevance_b, shift=1)
    moderator = moderator or ScriptedModerator()
    service = PanelService.from_models(
        model_a, model_b, moderator, store=PanelStore(directory / "panel.sqlite3"),
        index_path=base.index.path, corpus_path=base.corpus_path, embedder=base.embedder,
        clock=lambda: now[0], trace_dir=directory / "traces", on_result=on_result, **kwargs)
    service.models = (model_a, model_b, moderator)
    return service
