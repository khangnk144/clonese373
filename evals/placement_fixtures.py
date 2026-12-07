"""TEST FIXTURE — synthetic, self-written, never served.

Placement bank fixtures and an OFFLINE scripted model for UC-01 tests and evals only. Every
passage/script has `source: "test_fixture"`, which the real bank file loader refuses, so these
items can never reach a learner through the application."""

import json
import re

from agent.placement.estimator import END, START

FIXTURE_SOURCE = "test_fixture"
FULL_COUNTS = {"low": 10, "mid": 15, "high": 10}
THIN_COUNTS = {"low": 5, "mid": 10, "high": 5}
PER_STIMULUS = 5
WORD = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron".split()


def _question(skill: str, stim_id: str, n: int, level: str, tag_question: bool) -> dict:
    qid = f"{stim_id}-q{n}"
    kind = n % 3
    if kind == 2 and skill == "listening":
        q = {"question_type": "short_answer", "word_limit": 1, "answer_key": WORD[n % 15]}
    elif kind == 2:
        options = ["True", "False", "Not Given"]
        q = {"question_type": "true_false_not_given", "options": options,
             "answer_key": options[n % 3]}
    else:
        options = [f"{letter}. Fixture option {letter} for {qid}" for letter in "ABCD"]
        q = {"question_type": "multiple_choice", "options": options,
             "answer_key": options[n % 4]}
    q.update({"question_id": qid, "question_text": f"Fixture question {n} ({level}) in {stim_id}?",
              "evidence_span": "fixture", "explanation": "fixture"})
    if tag_question:
        q["difficulty"] = level
    return q


def _stimuli(skill: str, counts: dict) -> list[dict]:
    prefix = "fx-rd" if skill == "reading" else "fx-ls"
    stims = []
    for level, total in counts.items():
        for block in range(total // PER_STIMULUS):
            stim_id = f"{prefix}-{level}-{block + 1}"
            # Odd blocks tag the passage/script, even blocks tag each question: both paths covered.
            on_question = block % 2 == 0
            stim = {"item_id": stim_id, "skill": skill, "topic": f"Fixture {skill} {level} {block}",
                    "source": FIXTURE_SOURCE, "license": "CC0-1.0", "author": "nhom-38 fixture",
                    "verification": {"status": "approved", "reviewer": "fixture",
                                     "reviewed_at": "2026-11-25"},
                    "difficulty_review": {"status": "approved", "reviewer": "fixture",
                                          "reviewed_at": "2026-11-25"},
                    "questions": [_question(skill, stim_id, n, level, on_question)
                                  for n in range(1, PER_STIMULUS + 1)]}
            if not on_question:
                stim["difficulty"] = level
            if skill == "reading":
                stim["passage"] = f"FIXTURE PASSAGE {stim_id}. Synthetic text for tests."
            else:
                stim["transcript"] = f"FIXTURE TRANSCRIPT {stim_id}."
                stim["audio_url"] = "https://example.invalid/fx.mp3"
            stims.append(stim)
    return stims


def _productive() -> dict:
    return {
        "writing": [{"item_id": "fx-wt2-1", "task_type": "task2",
                     "prompt": "Fixture prompt: some people think cities should ban cars from "
                               "the centre. Do you agree or disagree?"},
                    {"item_id": "fx-wt1-1", "task_type": "task1", "prompt": "Fixture chart."}],
        "speaking": [{"item_id": "fx-sp-1", "part1": [
            "Fixture question one: where do you live?", "Fixture question two: do you work?",
            "Fixture question three: what do you do at weekends?",
            "Fixture question four: do you like reading?", "Fixture question five: why?"]}],
    }


def fixture_bank(counts: dict | None = None) -> dict:
    counts = counts or FULL_COUNTS
    return {"reading": _stimuli("reading", counts), "listening": _stimuli("listening", counts),
            **_productive()}


def thin_fixture_bank() -> dict:
    """Exactly the minimum to start (5/10/5): later clusters can hit level_exhausted."""
    return fixture_bank(THIN_COUNTS)


def untagged_fixture_bank() -> dict:
    bank = fixture_bank()
    for skill in ("reading", "listening"):
        for stim in bank[skill]:
            stim.pop("difficulty", None)
            for q in stim["questions"]:
                q.pop("difficulty", None)
    return bank


def answer_for(item: dict, correct: bool) -> dict:
    """Test-side answer built from the FIXTURE key (never from an API response)."""
    key = item["answer_key"]
    if item["question_type"] == "short_answer":
        return {"text": key if correct else "xxxx"}
    index = item["options"].index(key)
    return {"choice": index if correct else (index + 1) % len(item["options"])}


class ScriptedPlacementModel:
    """OFFLINE scripted estimator: returns pre-set bands, no LLM. Tests plumbing only."""

    def __init__(self, writing_band=5.5, speaking_band=5.5, invalid_times=0,
                 fabricate_quote=False):
        self.bands = {"writing": writing_band, "speaking": speaking_band}
        self.invalid_left = invalid_times
        self.fabricate_quote = fabricate_quote
        self.calls = []

    def complete(self, messages, trace, **kwargs):
        data = json.loads(messages[1]["content"].split("\n", 1)[1])
        skill = data["skill"]
        self.calls.append({"skill": skill, **kwargs})
        trace.emit("model_completed", model="SCRIPTED_OFFLINE_ONLY",
                   prompt_version=kwargs.get("prompt_version"))
        if self.invalid_left > 0:
            self.invalid_left -= 1
            return '{"band": 12, "evidence": "x"}'
        if self.fabricate_quote:
            self.fabricate_quote = False
            quote = "this sentence was never written by the learner"
        else:
            text = data["learner_response"].removeprefix(START).removesuffix(END).strip()
            quote = " ".join(re.split(r"\s+", text)[:5])
        return json.dumps({"band": self.bands[skill], "quote": quote,
                           "evidence": "Ước lượng kịch bản offline, không phải chấm thật."},
                          ensure_ascii=False)
