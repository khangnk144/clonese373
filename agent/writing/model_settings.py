"""UC-02 model settings: the Writing final answer is long, so it gets a longer timeout and a larger
output budget. The UIT server context (32,768 tokens) includes the prompt, so every call is also
guarded (see token_budget.py).

Only UC-02 uses this; other use cases keep Settings.load() unchanged."""

import dataclasses
import math
import os

DEFAULT_TIMEOUT_SECONDS = 300.0
DEFAULT_MAX_TOKENS = 8192
DEFAULT_CONTEXT_TOKENS = 32768


def positive_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    try:
        value = int(raw) if raw else default
    except ValueError:
        value = 0
    if value <= 0:
        raise ValueError(f"{name} phải là một số nguyên dương (token).")
    return value


def writing_settings(settings):
    """Timeout = max(global MODEL_TIMEOUT_SECONDS, WRITING_MODEL_TIMEOUT_SECONDS or 300);
    max_tokens = max(global MODEL_MAX_TOKENS, WRITING_MODEL_MAX_TOKENS or 8192).

    The Writing variables can raise the global values, never lower them."""
    raw = os.getenv("WRITING_MODEL_TIMEOUT_SECONDS", "").strip()
    try:
        writing = float(raw) if raw else DEFAULT_TIMEOUT_SECONDS
    except ValueError:
        writing = math.nan
    if not math.isfinite(writing) or writing <= 0:
        raise ValueError("WRITING_MODEL_TIMEOUT_SECONDS phải là một số dương hữu hạn (giây).")
    max_tokens = positive_int_env("WRITING_MODEL_MAX_TOKENS", DEFAULT_MAX_TOKENS)
    return dataclasses.replace(
        settings, timeout=max(settings.timeout, writing),
        max_tokens=max(settings.max_tokens, max_tokens),
    )
