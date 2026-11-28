"""Moderator agent: one LLM call (plus up to 2 repairs) that returns a validated decision.

The model gets no tools and no write access; code validates every number it returns."""

import inspect
import json

from pydantic import ValidationError

from agent.panel.models import ModeratorDraft, ModeratorOutput, Usage
from agent.panel.moderator_input import build_messages
from agent.panel.moderator_validation import invalid_output, validate_moderator
from agent.panel.roles import MODERATOR_PROMPT_VERSION
from agent.writing.repair_hints import describe_validation_error

MAX_REPAIRS = 2


def parse_draft(content: str) -> ModeratorDraft:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[4:] if text.lower().startswith("json") else text
    return ModeratorDraft.model_validate_json(text.strip())


def complete_with(model, messages, trace, prompt_version):
    params = inspect.signature(model.complete).parameters
    kwargs = {}
    if "schema" in params:
        kwargs["schema"] = ModeratorDraft.model_json_schema()
    if "prompt_version" in params:
        kwargs["prompt_version"] = prompt_version
    return model.complete(messages, trace, **kwargs)


class ModeratorAgent:
    def __init__(self, model, prompt_version: str = MODERATOR_PROMPT_VERSION):
        self.model = model
        self.prompt_version = prompt_version

    def run(self, item: dict, essay: str, checks: dict, assess_a: dict, assess_b: dict,
            trace) -> ModeratorOutput:
        """Model/transport errors propagate (the run fails and is saved); an answer that stays
        invalid after 2 repairs comes back as `valid=False` so code can escalate."""
        messages = build_messages(item, essay, checks, assess_a, assess_b)
        repairs, reason = 0, ""
        meta = {"model": "unknown", "prompt_version": self.prompt_version, "run_id": trace.run_id,
                "usage": Usage(), "repairs": 0}
        while True:
            content = complete_with(self.model, messages, trace, self.prompt_version)
            meta["repairs"] = repairs
            try:
                draft = parse_draft(content)
                trace.emit("moderator_draft_parsed", decision=draft.decision)
                return validate_moderator(draft, task_type=item["task_type"], assess_a=assess_a,
                                          assess_b=assess_b, meta=meta)
            except (ValidationError, json.JSONDecodeError) as error:
                reason = (describe_validation_error(error) if isinstance(error, ValidationError)
                          else "Reply must be one JSON object matching the schema.")
            except ValueError as error:
                reason = str(error)
            trace.emit("schema_repair", repair=repairs + 1, node="moderator")
            if repairs >= MAX_REPAIRS:
                return invalid_output(reason, meta)
            repairs += 1
            messages = messages + [
                {"role": "assistant", "content": content},
                {"role": "user", "content": "Validation failed. Fix: " + reason[:1200]}]
