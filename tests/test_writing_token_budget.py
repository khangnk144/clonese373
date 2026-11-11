"""UC-02 output budget: the 32k server context includes the prompt; UC-03 keeps its 3000."""

import json

import httpx
import pytest

from agent import provider
from agent.config import Settings
from agent.provider import ModelError
from agent.trace import Trace
from agent.writing.graph import bind_prompt_version
from agent.writing.model_settings import writing_settings
from agent.writing.token_budget import (
    MARGIN_TOKENS,
    MIN_OUTPUT_TOKENS,
    BudgetedModel,
    estimate_prompt_tokens,
    output_budget,
)


def msgs(chars):
    return [{"role": "user", "content": "x" * chars}]


def test_estimate_is_chars_over_three_rounded_up_plus_margin():
    assert estimate_prompt_tokens(msgs(300)) == 100 + MARGIN_TOKENS
    assert estimate_prompt_tokens([{"content": "a" * 4}, {"content": "b" * 4}]) == 3 + MARGIN_TOKENS


def test_short_prompt_keeps_the_configured_budget():
    assert output_budget(msgs(3000), 8192, 32768) == 8192


def test_long_prompt_shrinks_the_budget():
    # 60,000 chars -> 20,000 + 512 prompt tokens -> 32,768 - 20,512 = 12,256 > 8192: still configured
    assert output_budget(msgs(60000), 8192, 32768) == 8192
    # 75,000 chars -> 25,512 -> 7,256 left
    assert output_budget(msgs(75000), 8192, 32768) == 32768 - 25000 - MARGIN_TOKENS


def test_below_the_floor_is_a_clear_model_error():
    left = MIN_OUTPUT_TOKENS - 1
    chars = (32768 - MARGIN_TOKENS - left) * 3
    with pytest.raises(ModelError, match="quá dài"):
        output_budget(msgs(chars), 8192, 32768)
    assert output_budget(msgs(chars - 3), 8192, 32768) == MIN_OUTPUT_TOKENS


def test_context_env_is_validated(monkeypatch):
    class Fake:
        settings = Settings(api_key="k")

    monkeypatch.setenv("WRITING_MODEL_CONTEXT_TOKENS", "4096")
    assert BudgetedModel(Fake()).context_tokens == 4096
    monkeypatch.setenv("WRITING_MODEL_CONTEXT_TOKENS", "0")
    with pytest.raises(ValueError, match="WRITING_MODEL_CONTEXT_TOKENS"):
        BudgetedModel(Fake())


def capture(monkeypatch, tmp_path):
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        reply = {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
        return httpx.Response(200, json=reply)

    real = httpx.Client
    monkeypatch.setattr(provider.httpx, "Client",
                        lambda **options: real(transport=httpx.MockTransport(handler)))
    return sent, Trace(tmp_path)


def test_uc03_path_still_sends_3000(monkeypatch, tmp_path):
    sent, trace = capture(monkeypatch, tmp_path)
    provider.OpenAICompatModel(Settings(api_key="k")).complete(msgs(10), trace)
    assert sent[0]["max_tokens"] == 3000
    started = [e for e in trace.events if e["event"] == "model_started"]
    assert started[0]["max_tokens"] == 3000


def test_writing_path_sends_the_guarded_budget_and_traces_it(monkeypatch, tmp_path):
    monkeypatch.delenv("WRITING_MODEL_MAX_TOKENS", raising=False)
    monkeypatch.delenv("WRITING_MODEL_CONTEXT_TOKENS", raising=False)
    sent, trace = capture(monkeypatch, tmp_path)
    model = BudgetedModel(provider.OpenAICompatModel(writing_settings(Settings(api_key="k"))))
    complete = bind_prompt_version(model)  # the graph wraps it exactly like this
    complete(msgs(3000), trace)
    complete(msgs(90000), trace)  # 30,000 + 512 prompt tokens -> 2,256 left
    assert [p["max_tokens"] for p in sent] == [8192, 32768 - 30000 - MARGIN_TOKENS]
    started = [e["max_tokens"] for e in trace.events if e["event"] == "model_started"]
    assert started == [8192, 2256]
    assert all(p["max_tokens"] <= 8192 for p in sent)


def test_oversized_prompt_is_not_sent(monkeypatch, tmp_path):
    sent, trace = capture(monkeypatch, tmp_path)
    model = BudgetedModel(provider.OpenAICompatModel(writing_settings(Settings(api_key="k"))))
    with pytest.raises(ModelError, match="quá dài"):
        model.complete(msgs(100000), trace)
    assert sent == []
    assert [e["error_type"] for e in trace.events if e["event"] == "model_error"] == [
        "ContextBudgetExceeded"]
