import dataclasses

import pytest

from agent.config import Settings
from agent.writing.model_settings import writing_settings


def base(timeout=90.0):
    return dataclasses.replace(Settings(api_key="k"), timeout=timeout)


def test_default_is_300_and_the_input_is_not_mutated(monkeypatch):
    monkeypatch.delenv("WRITING_MODEL_TIMEOUT_SECONDS", raising=False)
    settings = base()
    assert writing_settings(settings).timeout == 300.0 and settings.timeout == 90.0


def test_env_can_raise_but_never_lower_the_global_timeout(monkeypatch):
    monkeypatch.setenv("WRITING_MODEL_TIMEOUT_SECONDS", "300")
    assert writing_settings(base(90)).timeout == 300.0
    monkeypatch.setenv("WRITING_MODEL_TIMEOUT_SECONDS", "30")
    assert writing_settings(base(90)).timeout == 90.0
    assert writing_settings(base(500)).timeout == 500.0


def test_blank_env_uses_the_default_and_garbage_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("WRITING_MODEL_TIMEOUT_SECONDS", " ")
    assert writing_settings(base()).timeout == 300.0
    monkeypatch.setenv("WRITING_MODEL_TIMEOUT_SECONDS", "soon")
    with pytest.raises(ValueError, match="WRITING_MODEL_TIMEOUT_SECONDS"):
        writing_settings(base())


@pytest.mark.parametrize("value", ["inf", "-inf", "nan", "-5", "0", "0.0"])
def test_non_finite_or_non_positive_values_are_rejected(monkeypatch, value):
    monkeypatch.setenv("WRITING_MODEL_TIMEOUT_SECONDS", value)
    with pytest.raises(ValueError, match="WRITING_MODEL_TIMEOUT_SECONDS"):
        writing_settings(base())


def test_max_tokens_default_is_8192_and_env_only_raises(monkeypatch):
    monkeypatch.delenv("WRITING_MODEL_MAX_TOKENS", raising=False)
    settings = base()
    assert writing_settings(settings).max_tokens == 8192 and settings.max_tokens == 3000
    monkeypatch.setenv("WRITING_MODEL_MAX_TOKENS", "12000")
    assert writing_settings(settings).max_tokens == 12000
    monkeypatch.setenv("WRITING_MODEL_MAX_TOKENS", "1000")
    assert writing_settings(settings).max_tokens == 3000
    monkeypatch.setenv("WRITING_MODEL_MAX_TOKENS", " ")
    assert writing_settings(settings).max_tokens == 8192


@pytest.mark.parametrize("value", ["inf", "nan", "-5", "0", "81.5", "many"])
def test_invalid_max_tokens_is_a_clear_error(monkeypatch, value):
    monkeypatch.setenv("WRITING_MODEL_MAX_TOKENS", value)
    with pytest.raises(ValueError, match="WRITING_MODEL_MAX_TOKENS"):
        writing_settings(base())
