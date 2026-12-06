"""Learner-facing views built from explicit whitelists: no answer key, level or score ever leaks."""

import re

from agent.placement.bank import CHOICE_TYPES
from agent.placement.policy import CLUSTER_SIZE, RL_CAP, SKILL_MAX
from agent.placement.state import SUGGESTED_DURATION_SECONDS, PlacementState, pool_item

WRITING_MIN_WORDS, WRITING_MAX_WORDS = 100, 150
# An IELTS "Section/Part N" label tells the learner how hard a recording is meant to be.
_NUMBER = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
_SECTION_LABEL = re.compile(
    rf"^\s*(?:ielts\s+)?(?:section|part)\s*{_NUMBER}\b\s*(?:[—–:-]\s*)?", re.IGNORECASE)
LISTENING_TITLE = "Bài nghe"
SKILLS = ("reading", "listening", "writing", "speaking")
# Keys that must never appear in any response while the attempt is open (HTTP contract).
FORBIDDEN_CLIENT_KEYS = frozenset({
    "answer_key", "evidence_span", "explanation", "transcript", "difficulty", "level", "correct",
    "accuracy", "path", "adaptive_trace"})


def _blank_item(item_id: str, skill: str, question_type: str, number: int, prompt: str) -> dict:
    return {"item_id": item_id, "skill": skill, "question_type": question_type, "number": number,
            "prompt": prompt, "options": None, "word_limit": None, "min_words": None,
            "max_words": None, "stimulus": None}


def client_title(skill: str, title: str | None) -> str | None:
    if skill != "listening":
        return title
    shown = _SECTION_LABEL.sub("", title or "", count=1).strip()
    return shown or LISTENING_TITLE


def client_item(state: PlacementState) -> dict | None:
    phase, content, current = state["phase"], state["content"], state.get("current")
    if phase in ("reading", "listening") and current:
        item = pool_item(state, current)
        stim = content["stimuli"][item["stimulus_id"]]
        view = _blank_item(item["item_id"], item["skill"], item["question_type"],
                           state["rl_presented"], item["prompt"])
        if item["question_type"] in CHOICE_TYPES:
            view["options"] = list(item["options"])
        else:
            view["word_limit"] = item["word_limit"]
        view["stimulus"] = {key: stim[key] for key in
                            ("stimulus_id", "kind", "title", "text", "audio_url")}
        view["stimulus"]["title"] = client_title(item["skill"], stim["title"])
        return view
    if phase == "writing":
        writing = content["writing"]
        view = _blank_item(writing["item_id"], "writing", "writing_short_task2", 1,
                           writing["prompt"])
        return {**view, "min_words": WRITING_MIN_WORDS, "max_words": WRITING_MAX_WORDS}
    if phase == "speaking" and current:
        index = state["speaking_index"]
        return _blank_item(current, "speaking", "speaking_part1", index + 1,
                           content["speaking"]["questions"][index])
    return None


def _counts(state: PlacementState) -> dict:
    cluster = state.get("cluster")
    presented = {skill: sum(len(r["item_ids"]) for r in state["clusters"] if r["skill"] == skill)
                 + (cluster["served"] if cluster and cluster["skill"] == skill else 0)
                 for skill in ("reading", "listening")}
    answers = state["answers"].values()
    speaking = state.get("speaking_answers", [])
    answered = sum(not a["skipped"] for a in answers) + (1 if state.get("writing") else 0) \
        + sum(1 for a in speaking if a)
    skipped = sum(a["skipped"] for a in answers) + sum(1 for a in speaking if a is None)
    return {"rl_presented": state["rl_presented"], "rl_cap": RL_CAP,
            "skill_presented": presented, "skill_max": SKILL_MAX, "answered": answered,
            "skipped": skipped}


def _step(state: PlacementState) -> dict | None:
    phase, cluster = state["phase"], state.get("cluster")
    if phase in ("reading", "listening") and cluster:
        return {"cluster_index": cluster["index"], "position": cluster["served"],
                "of": CLUSTER_SIZE}
    if phase == "speaking":
        total = len(state["content"]["speaking"]["questions"])
        return {"cluster_index": None, "position": min(state["speaking_index"] + 1, total),
                "of": total}
    return None


def state_view(state: PlacementState, now: float, last_event: str | None = None,
               transition: dict | None = None) -> dict:
    meta, phase = state["meta"], state["phase"]
    item = client_item(state)
    awaiting = phase == "writing" or (phase == "speaking" and item is None)
    return {"attempt_id": meta["attempt_id"], "run_id": meta["run_id"],
            "learner_id": meta["learner_id"], "phase": phase,
            "sections": {skill: state["sections"][skill] for skill in SKILLS},
            "current_item": item, "step": _step(state), "counts": _counts(state),
            "draft_items": bool(state["content"].get("draft_items", False)),
            "awaiting_submit": awaiting, "last_event": last_event, "transition": transition,
            "started_at": meta["started_at"], "server_time": now,
            "suggested_duration_seconds": SUGGESTED_DURATION_SECONDS}
