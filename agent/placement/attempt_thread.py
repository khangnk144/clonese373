"""One placement attempt = one checkpointed LangGraph thread (thread_id = attempt_id).

Runs, inspects and force-cancels that thread, and writes its trace. Placement traces live in
their own folder: the generic trace readers (/api/srs/trace, the speaking and writing trace
routes) look only in the parent folder, so they can never return an open attempt's rows."""

from pathlib import Path

from agent.config import ROOT
from agent.placement.graph import CANCELLED, build_graph
from agent.placement.request_checks import PlacementError
from agent.placement.state import CLOSED_PHASES, PlacementContext
from agent.trace import Trace

TRACE_SUBDIR = "placement"


def thread_config(attempt_id: str) -> dict:
    return {"configurable": {"thread_id": attempt_id}}


class AttemptThreads:
    def __init__(self, checkpointer, clock, trace_dir: Path | None = None):
        self.graph = build_graph(checkpointer)
        self.clock = clock
        self.trace_dir = (trace_dir or ROOT / "runtime" / "traces") / TRACE_SUBDIR

    def trace(self, state: dict) -> Trace:
        return Trace(self.trace_dir, run_id=state["meta"]["run_id"])

    def snapshot(self, attempt_id: str):
        snap = self.graph.get_state(thread_config(attempt_id))
        if not snap.values:
            raise PlacementError(404, "attempt_not_found")
        return snap

    def closed_or_missing(self, attempt_id: str) -> bool:
        values = self.graph.get_state(thread_config(attempt_id)).values
        return not values or values["phase"] in CLOSED_PHASES

    def run(self, state: dict, value, model=None) -> dict:
        """Invoke once (a start state, a `Command(resume=...)`, or None to finish a failed step)."""
        config = thread_config(state["meta"]["attempt_id"])
        self.graph.invoke(value, config, context=PlacementContext(
            self.trace(state), self.clock, model), durability="exit")
        return self.graph.get_state(config).values

    def force_cancel(self, state: dict) -> dict:
        """End a thread stuck on a failed step without re-running that step: the update is
        applied as if `cancel_attempt` ran, whose only edge is END."""
        self.trace(state).emit("attempt_cancelled", phase=state["phase"], confirmed=True,
                               pending_step_dropped=True)
        config = thread_config(state["meta"]["attempt_id"])
        self.graph.update_state(config, dict(CANCELLED), as_node="cancel_attempt")
        return self.graph.get_state(config).values

    def delete_trace(self, attempt_id: str):
        values = self.graph.get_state(thread_config(attempt_id)).values
        if values:  # run_id is our own uuid4 hex, never learner input
            (self.trace_dir / f"{values['meta']['run_id']}.jsonl").unlink(missing_ok=True)

    def saved(self, state: dict):
        self.trace(state).emit(
            "tool_completed", tool="save_attempt", scope="current_attempt",
            arguments={"attempt_id": state["meta"]["attempt_id"], "phase": state["phase"]},
            result={"saved": True})
