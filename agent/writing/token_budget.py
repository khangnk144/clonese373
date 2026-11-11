"""Context guard for UC-02 model calls.

The UIT server rejects a request when prompt + max_tokens exceeds its context (32,768 tokens),
so each Writing call sends max_tokens = min(configured, context - estimated prompt tokens)."""

import math

from agent.config import PROMPT_VERSION
from agent.provider import ModelError
from agent.writing.model_settings import DEFAULT_CONTEXT_TOKENS, positive_int_env

CHARS_PER_TOKEN = 3  # conservative: Vietnamese/JSON text runs below the ~4 chars/token of English
MARGIN_TOKENS = 512
MIN_OUTPUT_TOKENS = 1024


def estimate_prompt_tokens(messages: list[dict]) -> int:
    chars = sum(len(str(m.get("content") or "")) for m in messages)
    return math.ceil(chars / CHARS_PER_TOKEN) + MARGIN_TOKENS


def output_budget(messages: list[dict], configured: int, context: int) -> int:
    budget = min(configured, context - estimate_prompt_tokens(messages))
    if budget < MIN_OUTPUT_TOKENS:
        raise ModelError(
            "Yêu cầu quá dài so với giới hạn ngữ cảnh của model: không còn đủ chỗ để sinh kết quả. "
            "Rút ngắn bài viết rồi thử lại."
        )
    return budget


class BudgetedModel:
    """Wraps a provider model for UC-02 only; UC-03 calls the provider directly."""

    def __init__(self, model):
        self.model = model
        self.context_tokens = positive_int_env("WRITING_MODEL_CONTEXT_TOKENS", DEFAULT_CONTEXT_TOKENS)

    def complete(self, messages, trace, schema=None, prompt_version=PROMPT_VERSION):
        try:
            budget = output_budget(messages, self.model.settings.max_tokens, self.context_tokens)
        except ModelError:
            trace.emit("model_error", error_type="ContextBudgetExceeded")
            raise
        return self.model.complete(messages, trace, schema=schema,
                                   prompt_version=prompt_version, max_tokens=budget)
