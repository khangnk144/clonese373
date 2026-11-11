"""Turn a Pydantic error on the model's final draft into a short, actionable repair message.

Only field paths and rule messages are used, never the input values (they can echo the essay)."""

from pydantic import ValidationError

HINTS = {
    "requests": "retrieve_descriptors takes {\"test_part\": ..., \"requests\": [{\"criterion\": "
                "..., \"query\": ..., \"band\": optional}, ...]} covering all four criteria in "
                "ONE call",
    "corrections": "corrections must contain 1-8 items: even for a strong essay give at least "
                   "one genuine improvement (category grammar, lexis, cohesion or task) with an "
                   "exact original from the essay",
    "evidence": "each criterion needs 1-3 evidence items {\"quote\": \"...\"}",
    "descriptor_refs": "each criterion needs 1-4 chunk_ids returned by retrieve_descriptors for "
                       "that criterion",
}


def describe_validation_error(error: ValidationError) -> str:
    parts = []
    for item in error.errors(include_input=False, include_url=False)[:6]:
        loc = list(item["loc"])
        if item["type"] == "extra_forbidden" and loc:
            loc[-1] = "<extra field>"  # the key is model-written text: do not echo it
        path = ".".join(str(p) for p in loc)
        hint = next((text for key, text in HINTS.items() if loc[-1:] == [key]), "")
        message = f"{item['msg']}" + (f" ({hint})" if hint else "")
        parts.append(f"{path}: {message}" if path else message)
    return "; ".join(parts) or "the final result does not match the schema"
