"""Placement bank: file loading, eligibility, difficulty resolution and the per-attempt snapshot.

Difficulty comes from `question.difficulty`, else the passage/script `difficulty`, else the item is
untagged and never served. Any other value fails closed (`placement_bank_invalid`). A passage/script
is a draft (served only with drafts on) unless both `verification` and `difficulty_review` record an
approval: status "approved" with reviewer and reviewed_at.
Listening audio is an absolute http(s) URL or a same-origin URL to a file in data/bank/audio."""

import hashlib
import json
import re
from pathlib import Path

from agent.bank import drafts_enabled, load_bank
from agent.config import ROOT
from agent.placement.policy import CLUSTER_SIZE, LEVELS
from agent.writing.bank import load_writing_bank

MIN_PER_LEVEL = {"low": 5, "mid": 10, "high": 5}
CHOICE_TYPES = {"multiple_choice", "true_false_not_given", "yes_no_not_given"}
TEXT_TYPES = {"short_answer"}
FIXTURE_SOURCE = "test_fixture"
AUDIO_DIR = ROOT / "data" / "bank" / "audio"
AUDIO_ROUTE = "/api/placement/audio/"
AUDIO_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,99}\.mp3")
INSUFFICIENT = "Ngân hàng đề chưa đủ câu hỏi có gắn độ khó (difficulty) để chạy bài kiểm tra đầu vào."
INVALID = "Ngân hàng đề có giá trị không hợp lệ; cần sửa trước khi chạy bài kiểm tra đầu vào."


class BankUnavailable(Exception):
    """Start refused: the bank cannot run a placement test. `payload` is the contract body."""

    def __init__(self, code: str, payload: dict):
        super().__init__(code)
        self.code = code
        self.payload = payload


def load_placement_bank(directory: Path | None = None) -> dict:
    """Raw R/L files plus the validated Writing/Speaking banks. Fixtures are refused here."""
    directory = directory or ROOT / "data" / "bank"
    raw = {}
    for skill in ("reading", "listening"):
        raw[skill] = json.loads((directory / f"{skill}.json").read_text(encoding="utf-8"))
        if any(isinstance(s, dict) and s.get("source") == FIXTURE_SOURCE for s in raw[skill]):
            raise ValueError("Test fixtures can never be served from the bank files.")
    raw["writing"] = load_writing_bank(directory / "writing.json")
    raw["speaking"] = load_bank(directory / "speaking.json")
    return raw


def bank_version(raw: dict) -> str:
    text = json.dumps(raw, sort_keys=True, ensure_ascii=False)
    return "placement-bank-v1:" + hashlib.sha256(text.encode()).hexdigest()[:12]


def _stimulus_problem(skill: str, stim: dict, allow_drafts: bool) -> str | None:
    for key in ("source", "license"):
        if not isinstance(stim.get(key), str) or not stim[key].strip():
            return f"missing_{key}"
    if not allow_drafts:  # fail closed: anything short of a recorded approval is a draft
        if not approved(stim.get("verification")):
            return "pending_human_review"
        if not approved(stim.get("difficulty_review")):
            return "difficulty_pending_review"
    return _audio_problem(stim.get("audio_url")) if skill == "listening" else None


def approved(review) -> bool:
    """Same rule as the Speaking bank: status "approved" with reviewer and reviewed_at set."""
    return isinstance(review, dict) and review.get("status") == "approved" and all(
        isinstance(review.get(k), str) and review[k].strip() for k in ("reviewer", "reviewed_at"))


def audio_file(name: str) -> Path | None:
    """The bank audio file for a same-origin URL name, or None (mp3 in AUDIO_DIR only)."""
    if not AUDIO_NAME.fullmatch(name):
        return None
    path = AUDIO_DIR / name
    # A link inside the folder must not lead outside it.
    return path if path.is_file() and path.resolve().parent == AUDIO_DIR.resolve() else None


def _audio_problem(url) -> str | None:
    if isinstance(url, str) and url.startswith(("https://", "http://")):
        return None
    name = url.removeprefix(AUDIO_ROUTE) if isinstance(url, str) else ""
    if isinstance(url, str) and url.startswith(AUDIO_ROUTE) and AUDIO_NAME.fullmatch(name):
        return None if audio_file(name) else "missing_audio_file"
    return "missing_audio_url"


def _group_of(stim: dict, question_id: str) -> dict | None:
    return next((g for g in stim.get("question_groups", [])
                 if question_id in g["question_ids"]), None)


def _item(skill: str, stim: dict, q: dict, level: str, group: dict | None) -> dict:
    instruction = q.get("task_instruction") or (group or {}).get("instruction")
    return {"item_id": q["question_id"], "skill": skill, "question_type": q["question_type"],
            "prompt": " ".join(filter(None, (instruction, q["question_text"]))),
            "options": q.get("options"), "word_limit": q.get("word_limit"),
            "answer_key": q.get("answer_key"), "accepted_answers": q.get("accepted_answers", []),
            "difficulty": level, "stimulus_id": stim["item_id"]}


def _stimulus(skill: str, stim: dict) -> dict:
    listening = skill == "listening"
    return {"stimulus_id": stim["item_id"], "kind": "audio" if listening else "passage",
            "title": stim.get("topic"), "text": None if listening else stim.get("passage"),
            "audio_url": stim.get("audio_url") if listening else None}


def _key_problem(item: dict) -> str | None:
    if not isinstance(item["answer_key"], str) or not item["answer_key"].strip():
        return "tagged item needs an answer_key"
    if item["question_type"] in CHOICE_TYPES and item["answer_key"] not in (item["options"] or []):
        return "answer_key must be one of the options"
    return None


def _scan_objective(skill, stims, allow_drafts, report, pool, stimuli):
    for stim in stims:
        problem = _stimulus_problem(skill, stim, allow_drafts)
        if problem:
            report["excluded"].append({"stimulus_id": stim.get("item_id"), "reason": problem})
        for q in stim.get("questions", []):
            level = q.get("difficulty") if q.get("difficulty") is not None else stim.get("difficulty")
            if level is None:
                report["untagged"][skill] += 1
                continue
            if level not in LEVELS:
                report["invalid"].append({"item_id": q.get("question_id"),
                                          "reason": "difficulty must be low|mid|high"})
                continue
            if problem:
                continue
            group = _group_of(stim, q.get("question_id"))
            # Matching / choose-N need a shared option list, so they stay mock-exam only. Note,
            # table and flow-chart blanks are served as their own sentence (`question_text`).
            if q.get("question_type") not in CHOICE_TYPES | TEXT_TYPES:
                report["excluded"].append({"stimulus_id": stim["item_id"], "item_id":
                                           q.get("question_id"), "reason": "unsupported_question_type"})
                continue
            item = _item(skill, stim, q, level, group)
            if key_problem := _key_problem(item):
                report["invalid"].append({"item_id": item["item_id"], "reason": key_problem})
                continue
            pool[skill].append(item)
            stimuli[stim["item_id"]] = _stimulus(skill, stim)


def _empty_report() -> dict:
    return {"requirements": {"cluster_size": CLUSTER_SIZE, "min_items_per_level": MIN_PER_LEVEL},
            "missing": [], "untagged": {"reading": 0, "listening": 0}, "excluded": [],
            "invalid": []}


def unreadable_bank(error: ValueError) -> BankUnavailable:
    """A bank file that fails its own loader validation: fail closed with the reason."""
    report = _empty_report()
    report["invalid"].append({"item_id": None, "reason": str(error)[:200]})
    return BankUnavailable("placement_bank_invalid", {"detail": INVALID, **report})


def build_content(raw: dict, attempt_id: str, *, allow_drafts: bool | None = None) -> dict:
    """Frozen snapshot for one attempt, or BankUnavailable with the full missing report."""
    allow = drafts_enabled() if allow_drafts is None else allow_drafts
    report = _empty_report()
    pool, stimuli = {"reading": [], "listening": []}, {}
    for skill in ("reading", "listening"):
        _scan_objective(skill, raw[skill], allow, report, pool, stimuli)
        for level in LEVELS:
            available = sum(1 for i in pool[skill] if i["difficulty"] == level)
            if available < MIN_PER_LEVEL[level]:
                report["missing"].append({"skill": skill, "difficulty": level,
                                          "required": MIN_PER_LEVEL[level], "available": available})
    writing = [w for w in raw["writing"] if w.get("task_type") == "task2"]
    for skill, options in (("writing", writing), ("speaking", raw["speaking"])):
        if not options:
            report["missing"].append({"skill": skill, "difficulty": None, "required": 1,
                                      "available": 0})
    if report["invalid"]:
        raise BankUnavailable("placement_bank_invalid", {"detail": INVALID, **report})
    if report["missing"]:
        raise BankUnavailable("placement_bank_insufficient", {"detail": INSUFFICIENT, **report})
    pick = int(attempt_id[:8], 16)
    w_item, s_set = writing[pick % len(writing)], raw["speaking"][pick % len(raw["speaking"])]
    served = {s["item_id"] for skill in ("reading", "listening") for s in raw[skill]
              if s.get("item_id") in stimuli}
    draft = any(not (approved(s.get("verification")) and approved(s.get("difficulty_review")))
                for skill in ("reading", "listening") for s in raw[skill]
                if s.get("item_id") in served)
    return {"pool": pool, "stimuli": stimuli,
            # True when the pool holds a Reading/Listening stimulus without a recorded approval
            # (only possible with ALLOW_DRAFT_BANK=1): the UI shows a "draft" badge.
            "draft_items": draft,
            "writing": {"item_id": w_item["item_id"], "prompt": w_item["prompt"]},
            "speaking": {"set_id": s_set["item_id"], "questions": list(s_set["part1"])},
            "report": {"untagged": report["untagged"], "excluded": len(report["excluded"]),
                       "pool": {s: {lv: sum(1 for i in pool[s] if i["difficulty"] == lv)
                                    for lv in LEVELS} for s in pool}}}
