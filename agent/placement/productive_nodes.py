"""Writing and Speaking graph nodes: record the learner's confirmed submissions (no scoring here)."""

from langgraph.runtime import Runtime

from agent.placement.state import PlacementContext, PlacementState, speaking_item_id
from agent.writing.checks import count_words


def record_writing(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    """Confirmed, irreversible Writing submit. Blank text = the learner skipped Writing."""
    text = (state["action"].get("text") or "").strip()
    words = count_words(text) if text else 0
    runtime.context.trace.emit("tool_completed", tool="submit_section",
                               arguments={"skill": "writing", "confirmed": True},
                               result={"word_count": words, "skipped": not text})
    sections = {**state["sections"], "writing": "completed" if text else "skipped",
                "speaking": "in_progress"}
    return {"writing": {"text": text, "words": words} if text else None, "phase": "speaking",
            "sections": sections, "speaking_index": 0, "speaking_answers": []}


def serve_speaking(state: PlacementState) -> dict:
    index = state["speaking_index"]
    if index < len(state["content"]["speaking"]["questions"]):
        return {"current": speaking_item_id(state, index)}
    return {"current": None}


def after_serve_speaking(state: PlacementState) -> str:
    return "question" if state["current"] else "all_answered"


def record_speaking(state: PlacementState) -> dict:
    action = state["action"]
    answer = None if action.get("skipped") else action["text"].strip()
    return {"speaking_answers": state["speaking_answers"] + [answer],
            "speaking_index": state["speaking_index"] + 1, "current": None}


def close_speaking(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    """Confirmed Speaking submit: unanswered questions count as skipped."""
    total = len(state["content"]["speaking"]["questions"])
    answers = state["speaking_answers"] + [None] * (total - len(state["speaking_answers"]))
    answered = sum(1 for a in answers if a)
    runtime.context.trace.emit("tool_completed", tool="submit_section",
                               arguments={"skill": "speaking", "confirmed": True},
                               result={"answered": answered, "skipped": total - answered})
    sections = {**state["sections"], "speaking": "completed" if answered else "skipped"}
    return {"speaking_answers": answers, "sections": sections, "phase": "finalizing",
            "current": None}
