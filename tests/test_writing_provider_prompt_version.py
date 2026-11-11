"""The provider traces the prompt version of the caller; UC-03 keeps `speaking-v2.1`."""

import httpx

from agent import provider
from agent.config import PROMPT_VERSION, Settings
from agent.trace import Trace
from agent.writing.graph import WRITING_PROMPT_VERSION
from evals import writing_essays as essays
from evals.writing_fixtures import ScriptedWritingModel, make_writing_service


def model_started_versions(monkeypatch, tmp_path, **kwargs):
    def handler(request):
        reply = {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
        return httpx.Response(200, json=reply)

    real = httpx.Client
    monkeypatch.setattr(provider.httpx, "Client",
                        lambda **options: real(transport=httpx.MockTransport(handler)))
    trace = Trace(tmp_path)
    provider.OpenAICompatModel(Settings(api_key="k")).complete([], trace, **kwargs)
    return [e["prompt_version"] for e in trace.events if e["event"] == "model_started"]


def test_default_prompt_version_is_unchanged_for_uc03(monkeypatch, tmp_path):
    assert model_started_versions(monkeypatch, tmp_path) == [PROMPT_VERSION] == ["speaking-v2.1"]


def test_caller_can_set_the_prompt_version(monkeypatch, tmp_path):
    assert model_started_versions(
        monkeypatch, tmp_path, prompt_version="writing-v1.0") == ["writing-v1.0"]


def test_writing_graph_passes_its_prompt_version_to_models_that_accept_it(tmp_path, monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")
    seen = []

    class Versioned(ScriptedWritingModel):
        def complete(self, messages, trace, prompt_version=None):
            seen.append(prompt_version)
            return super().complete(messages, trace)

    service, _ = make_writing_service(tmp_path, Versioned())
    assert service.assess(essays.T2_ITEM, essays.NORMAL_T2).status == "completed"
    assert seen and set(seen) == {WRITING_PROMPT_VERSION}
    assert WRITING_PROMPT_VERSION != PROMPT_VERSION
