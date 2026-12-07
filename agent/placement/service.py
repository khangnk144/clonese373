"""UC-01 orchestration over the LangGraph workflow: ownership, claims, idempotency, resume.

Each mutating call validates the learner input first, then resumes the paused gate once with
`Command(resume=action)`. A node after a gate can still raise (disk, database, a code invariant):
the thread then waits on that node with no gate open, and the next call finishes it first.
The claim is per process: run a single uvicorn worker."""

import time
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from agent.placement.assemble import processing_envelope
from agent.placement.attempt_thread import AttemptThreads
from agent.placement.bank import bank_version, build_content, load_placement_bank, unreadable_bank
from agent.placement.claims import claim
from agent.placement.estimator import needs_model
from agent.placement.request_checks import PlacementError, answer_action, fingerprint, submit_action
from agent.placement.state import CLOSED_PHASES, OPEN_PHASES, initial_state, pool_item
from agent.placement.storage import PlacementStore
from agent.placement.views import state_view

CANCEL = {"type": "cancel", "confirmed": True}


class PlacementService:
    def __init__(self, store: PlacementStore, model_factory=None, bank_loader=None, clock=None,
                 trace_dir: Path | None = None, allow_drafts: bool | None = None):
        self.store = store
        self.model_factory = model_factory
        self.bank_loader = bank_loader or load_placement_bank
        self.clock = clock or time.time
        self.threads = AttemptThreads(store.checkpointer, self.clock, trace_dir)
        self.graph, self.trace_dir = self.threads.graph, self.threads.trace_dir
        self._run, self._snapshot = self.threads.run, self.threads.snapshot
        self.allow_drafts = allow_drafts

    def _claim(self, key: str):
        return claim(self.store.path, key)

    def _owned(self, learner_id: str, attempt_id: str) -> dict:
        row = self.store.get(attempt_id)
        if not row or row["learner_id"] != learner_id:  # another learner's attempt: no leak
            raise PlacementError(404, "attempt_not_found")
        return row

    def start(self, learner_id: str, request_id: str) -> tuple[int, dict]:
        with self._claim(f"learner:{learner_id}"):
            active = self.store.active_for(learner_id)
            if active and self.threads.closed_or_missing(active["attempt_id"]):
                # The process died before the row was updated: the thread says it is not open.
                self.store.record(active["attempt_id"], active=False)
                active = None
            if active:
                started = active["start_request"]
                if started and started["id"] == request_id:
                    return started["status"], started["body"]
                raise PlacementError(409, "active_attempt_exists",
                                     attempt_id=active["attempt_id"])
            try:
                raw = self.bank_loader()
            except ValueError as exc:  # a bank file breaks its own validation
                raise unreadable_bank(exc) from None
            attempt_id, run_id = uuid4().hex, uuid4().hex
            content = build_content(raw, attempt_id, allow_drafts=self.allow_drafts)
            report = content.pop("report")
            state = initial_state(attempt_id, run_id, learner_id, self.clock(),
                                  bank_version(raw), content)
            self.threads.trace(state).emit(
                "run_started", use_case="UC01", attempt_id=attempt_id,
                bank_version=state["meta"]["bank_version"], **report)
            self.store.create(attempt_id, learner_id)
            try:
                state = self._run(state, state)
            except Exception:
                self.store.delete(attempt_id)
                raise
            view = state_view(state, self.clock(), "started")
            self.store.record(attempt_id, active=True,
                              start_request={"id": request_id, "status": 201, "body": view})
            self.threads.saved(state)
            return 201, view

    def get(self, learner_id: str, attempt_id: str) -> dict:
        self._owned(learner_id, attempt_id)
        return state_view(self._snapshot(attempt_id).values, self.clock())

    def _mutate(self, learner_id, attempt_id, route, body, apply) -> tuple[int, dict]:
        with self._claim(attempt_id):
            last = self._owned(learner_id, attempt_id)["last_request"]
            digest = fingerprint(route, body)
            if last and last["id"] == body["request_id"]:
                if last["fingerprint"] != digest:
                    raise PlacementError(409, "request_id_reused")
                return last["status"], last["body"]
            snap = self._snapshot(attempt_id)
            state = snap.values
            if state["phase"] in CLOSED_PHASES:
                raise PlacementError(409, "attempt_closed")
            paused = bool(snap.interrupts)
            if not paused and route != "cancel" and state["phase"] in OPEN_PHASES:
                # An earlier call's step failed after its gate. Finish it with the action it
                # already holds; that action is applied, so this request must resync first.
                after = self._run(state, None)
                self.threads.saved(after)
                raise PlacementError(409, "item_not_current", current_item_id=after.get("current"))
            after, event = apply(state, paused)
            transition = None
            if event == "section_submitted" or (after["phase"] != state["phase"]
                                                and state["phase"] in OPEN_PHASES):
                transition = {"completed_skill": state["phase"], "next_phase": after["phase"]}
            view = state_view(after, self.clock(), event, transition)
            self.store.record(attempt_id, active=after["phase"] not in CLOSED_PHASES,
                              last_request={"id": body["request_id"], "fingerprint": digest,
                                            "status": 200, "body": view})
            self.threads.saved(after)
            return 200, view

    def answer(self, learner_id: str, attempt_id: str, body: dict) -> tuple[int, dict]:
        def apply(state, _paused):
            phase, current = state["phase"], state.get("current")
            if phase not in ("reading", "listening", "speaking"):
                raise PlacementError(409, "wrong_phase", phase=phase)
            if body.get("item_id") != current or current is None:
                raise PlacementError(409, "item_not_current", current_item_id=current)
            item = pool_item(state, current) if phase != "speaking" else None
            action = answer_action(item["question_type"] if item else "speaking_part1",
                                   item["options"] if item else None, body)
            after = self._run(state, Command(resume=action))
            if after["phase"] != phase:
                return after, "section_completed"
            grew = len(after["clusters"]) > len(state["clusters"])
            return after, "cluster_completed" if grew else "saved"
        return self._mutate(learner_id, attempt_id, "answer", body, apply)

    def submit(self, learner_id: str, attempt_id: str, skill: str, body: dict):
        def apply(state, _paused):
            action = submit_action(skill, state, body)
            return self._run(state, Command(resume=action)), "section_submitted"
        return self._mutate(learner_id, attempt_id, f"submit:{skill}", body, apply)

    def cancel(self, learner_id: str, attempt_id: str, body: dict):
        def apply(state, paused):
            if body.get("confirmed") is not True:
                raise PlacementError(400, "confirmation_required")
            if not paused:  # stuck on a failed step: cancel must still work
                return self.threads.force_cancel(state), "cancelled"
            return self._run(state, Command(resume=CANCEL)), "cancelled"
        return self._mutate(learner_id, attempt_id, "cancel", body, apply)

    def finalize(self, learner_id: str, attempt_id: str) -> dict:
        with self._claim(attempt_id):
            self._owned(learner_id, attempt_id)
            snap = self._snapshot(attempt_id)
            state = snap.values
            if state["phase"] == "completed":
                return state["envelope"]
            if state["phase"] != "finalizing":
                raise PlacementError(409, "wrong_phase", phase=state["phase"])
            model = self._model() if needs_model(state) else None
            # Paused at the finalize gate: resume it. Otherwise a crash interrupted finalize
            # mid-way: continue from the last checkpoint.
            value = Command(resume={"type": "finalize"}) if snap.interrupts else None
            after = self._run(state, value, model)
            envelope = after["envelope"]
            if envelope["status"] == "error":
                raise PlacementError(502, envelope["error"]["code"], envelope["error"]["message"],
                                     envelope=envelope)
            self.store.record(attempt_id, active=False)
            return envelope

    def _model(self):
        try:
            if self.model_factory is None:
                raise ValueError("no model factory")
            return self.model_factory()
        except ValueError:
            raise PlacementError(503, "model_not_configured") from None

    def result(self, learner_id: str, attempt_id: str) -> dict:
        self._owned(learner_id, attempt_id)
        state = self._snapshot(attempt_id).values
        return state.get("envelope") or processing_envelope(state)

    def trace_run_id(self, learner_id: str, attempt_id: str) -> str:
        self._owned(learner_id, attempt_id)
        state = self._snapshot(attempt_id).values
        if state["phase"] in OPEN_PHASES:
            raise PlacementError(409, "attempt_in_progress")
        return state["meta"]["run_id"]

    def delete(self, learner_id: str, attempt_id: str):
        """Privacy delete: the trace file goes first, so a failure leaves the attempt deletable."""
        with self._claim(attempt_id):
            self._owned(learner_id, attempt_id)
            self.threads.delete_trace(attempt_id)
            self.store.delete(attempt_id)
