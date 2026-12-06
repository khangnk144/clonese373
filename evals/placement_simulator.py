"""Drives UC-01 attempts through PlacementService, the same code path as the HTTP API.

Answer keys and levels are read from the FIXTURE bank object (test side), never from a response.
Learner model for profiles: P(correct) = 1 / (1 + exp(-1.5 * (B - c_level))),
c_low = 4.5, c_mid = 5.75, c_high = 7.0; per-item draws use random.Random(profile seed)."""

import json
import math
import random
from pathlib import Path
from uuid import uuid4

from agent.placement.attempt_thread import TRACE_SUBDIR
from agent.placement.service import PlacementService
from agent.placement.storage import PlacementStore
from agent.placement.views import FORBIDDEN_CLIENT_KEYS
from evals.placement_fixtures import ScriptedPlacementModel, answer_for, fixture_bank
from evals.placement_profile_texts import SPEAKING, WRITING

CENTRE = {"low": 4.5, "mid": 5.75, "high": 7.0}
SLOPE = 1.5
LEARNER = "local"


def make_service(workdir: Path, bank: dict | None = None, model=None,
                 clock=None) -> PlacementService:
    workdir.mkdir(parents=True, exist_ok=True)
    bank = bank or fixture_bank()
    model = model or ScriptedPlacementModel()
    return PlacementService(PlacementStore(workdir / "placement.sqlite3"), lambda: model,
                            lambda: bank, clock=clock, trace_dir=workdir / "traces",
                            allow_drafts=True)


def rid() -> str:
    return uuid4().hex


def item_keys(bank: dict) -> dict:
    """item_id -> question with its resolved level (test-side view of the fixture)."""
    keys = {}
    for skill in ("reading", "listening"):
        for stim in bank[skill]:
            for q in stim["questions"]:
                keys[q["question_id"]] = {**q, "level": q.get("difficulty") or stim.get("difficulty")}
    return keys


def answer(service, attempt_id: str, view: dict, keys: dict, outcome: str) -> dict:
    """Answer the current R/L item; outcome is correct | wrong | skip."""
    item_id = view["current_item"]["item_id"]
    if outcome == "skip":
        body = {"skipped": True}
    else:
        body = answer_for(keys[item_id], outcome == "correct")
    return service.answer(LEARNER, attempt_id, {"request_id": rid(), "item_id": item_id,
                                                **body})[1]


def walk_objective(service, attempt_id: str, view: dict, keys: dict, chooser) -> list[dict]:
    """Answer R/L until the stop rules move the attempt to Writing. chooser(view, key) -> outcome."""
    views = []
    while view["phase"] in ("reading", "listening"):
        view = answer(service, attempt_id, view, keys,
                      chooser(view, keys[view["current_item"]["item_id"]]))
        views.append(view)
    return views


def finish(service, attempt_id: str, writing_text: str, speaking: list[str | None]) -> list[dict]:
    """Submit Writing, answer Speaking (None = skip, list may stop early), submit Speaking."""
    views = [service.submit(LEARNER, attempt_id, "writing", {
        "request_id": rid(), "confirmed": True, "text": writing_text})[1]]
    for text in speaking:
        view = views[-1]
        if not view["current_item"]:
            break
        body = {"skipped": True} if text is None else {"text": text}
        views.append(service.answer(LEARNER, attempt_id, {
            "request_id": rid(), "item_id": view["current_item"]["item_id"], **body})[1])
    views.append(service.submit(LEARNER, attempt_id, "speaking",
                                {"request_id": rid(), "confirmed": True})[1])
    return views


def forbidden_keys(value) -> set:
    """Every contract-forbidden key found anywhere in a JSON value (recursive)."""
    if isinstance(value, dict):
        return (FORBIDDEN_CLIENT_KEYS & set(value)).union(*map(forbidden_keys, value.values()))
    if isinstance(value, list):
        return set().union(*map(forbidden_keys, value))
    return set()


def trace_rows(workdir: Path, run_id: str) -> list[dict]:
    path = workdir / "traces" / TRACE_SUBDIR / f"{run_id}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def profile_chooser(profile: dict):
    rng = random.Random(profile["seed"])
    skips = profile.get("skip_per_cluster", 0)

    def choose(view, key):
        if view["step"]["position"] <= skips:
            return "skip"
        if profile["rl_model"] == "random":
            options = key.get("options") or ["?", "?", "?", "?"]
            return "correct" if rng.random() < 1 / len(options) else "wrong"
        band = profile["reference"][view["phase"]]
        p = 1 / (1 + math.exp(-SLOPE * (band - CENTRE[key["level"]])))
        return "correct" if rng.random() < p else "wrong"
    return choose


def drive_to_finalizing(profile: dict, workdir: Path, model=None):
    """Start and answer every section for one profile -> (service, attempt_id, state views)."""
    bank = fixture_bank()
    model = model or ScriptedPlacementModel(profile["scripted"]["writing"],
                                            profile["scripted"]["speaking"])
    service = make_service(workdir, bank, model)
    _, view = service.start(LEARNER, rid())
    attempt_id = view["attempt_id"]
    views = [view] + walk_objective(service, attempt_id, view, item_keys(bank),
                                    profile_chooser(profile))
    views += finish(service, attempt_id, WRITING[profile["profile_id"]],
                    SPEAKING[profile["profile_id"]])
    return service, attempt_id, views


def run_profile(profile: dict, workdir: Path, model=None) -> tuple[dict, list[dict], list[dict]]:
    """Full attempt for one simulated learner -> (envelope, state responses, trace rows)."""
    service, attempt_id, views = drive_to_finalizing(profile, workdir, model)
    try:
        envelope = service.finalize(LEARNER, attempt_id)
        return envelope, views, trace_rows(workdir, views[0]["run_id"])
    finally:
        service.store.close()
