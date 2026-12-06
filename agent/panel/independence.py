"""Independence proof helpers: input hashing and the "B never sees A's output" assertion.

Hash and strings only; nothing here is written to a trace except sha256 digests."""

import hashlib
import inspect
import json

MIN_LEAK_CHARS = 8  # shorter strings cannot be told apart from ordinary words


class IndependenceViolation(RuntimeError):
    """An examiner's input contained text produced by the other examiner."""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def messages_sha256(messages: list[dict]) -> str:
    return sha256_text(json.dumps(messages, ensure_ascii=False, sort_keys=True))


class RecordingModel:
    """Wraps an examiner's model, keeping each call's input (kept in memory only, never stored).

    The first call's messages are the examiner's full initial input."""

    def __init__(self, model):
        self.model = model
        self.calls: list[list[dict]] = []
        self._params = set(inspect.signature(model.complete).parameters)

    def complete(self, messages, trace, schema=None, prompt_version=None, max_tokens=None):
        self.calls.append(json.loads(json.dumps(messages)))
        kwargs = {"schema": schema, "prompt_version": prompt_version, "max_tokens": max_tokens}
        extra = {k: v for k, v in kwargs.items() if k in self._params and v is not None}
        return self.model.complete(messages, trace, **extra)

    @property
    def first_input(self) -> list[dict]:
        return self.calls[0] if self.calls else []

    def input_sha256(self) -> str:
        return messages_sha256(self.first_input)

    def user_input_sha256(self) -> str:
        """The code-built user message (prompt + essay + checks), identical for both examiners."""
        return sha256_text(shared_user_text(self.first_input))

    def input_texts(self) -> list[str]:
        """Every system/user message sent in any call (assistant turns are the examiner's own)."""
        return [str(m.get("content", "")) for call in self.calls for m in call
                if m.get("role") != "assistant"]


def shared_user_text(first_input: list[dict]) -> str:
    return "\n".join(str(m.get("content", "")) for m in first_input if m.get("role") == "user")


def output_strings(assessment: dict) -> list[str]:
    """Free-text produced by an examiner: comments, evidence quotes, corrections."""
    found = []
    for criterion in assessment.get("criteria", []):
        found.append(criterion.get("comment", ""))
        found.extend(e.get("quote", "") for e in criterion.get("evidence", []))
    for correction in assessment.get("corrections", []):
        found.extend(correction.get(k, "") for k in ("original", "suggestion", "reason"))
    return [s for s in found if isinstance(s, str)]


def leaked_strings(input_texts: list[str], assessment: dict, shared_text: str) -> list[str]:
    """Output strings of `assessment` found in `input_texts`, ignoring strings that are part of
    the shared input anyway (evidence quotes are copied from the essay the examiner also reads)."""
    leaks = []
    for text in output_strings(assessment):
        if len(text) < MIN_LEAK_CHARS or text in shared_text:
            continue
        if any(text in chunk for chunk in input_texts):
            leaks.append(text)
    return leaks


def assert_independent(recorder_a: RecordingModel, recorder_b: RecordingModel,
                       assessment_a: dict, assessment_b: dict) -> dict:
    """Raise IndependenceViolation if either examiner's input holds the other's output; also
    require identical code-built user messages. Returns digests for the trace (no text)."""
    shared_a = shared_user_text(recorder_a.first_input)
    shared_b = shared_user_text(recorder_b.first_input)
    if shared_a != shared_b:
        raise IndependenceViolation("Hai giám khảo không nhận cùng một input do code dựng.")
    problems = []
    if leaked_strings(recorder_b.input_texts(), assessment_a, shared_b):
        problems.append("A->B")
    if leaked_strings(recorder_a.input_texts(), assessment_b, shared_a):
        problems.append("B->A")
    if problems:
        raise IndependenceViolation(
            "Input của một giám khảo chứa output của giám khảo kia (" + ", ".join(problems) + ").")
    return {"A": recorder_a.input_sha256(), "B": recorder_b.input_sha256(),
            "user_message": sha256_text(shared_a)}


