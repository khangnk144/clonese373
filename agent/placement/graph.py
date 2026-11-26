"""UC-01 placement workflow as a LangGraph StateGraph with human-in-the-loop gates.

One attempt = one checkpointed thread (thread_id = attempt_id). Every gate pauses with
`interrupt()`; each HTTP call resumes it once with `Command(resume=action)`. Gates only capture
the action; the nodes after them do the work. A node after a gate can still raise (trace write,
SQLite busy, a code invariant): the thread then waits on that node with the action already
consumed and no gate open. PlacementService finishes such a step on the next call, and cancel
always ends the thread (see agent/placement/attempt_thread.py).

  open_cluster -> serve_item -> await_answer* -> record_answer -> serve_item | score_cluster
  score_cluster --up/down/stay--> open_cluster ; --stop--> close_section -> open_cluster | writing_gate*
  writing_gate* -> record_writing -> serve_speaking -> await_speaking* | speaking_gate*
  await_speaking* -> record_speaking -> serve_speaking ; submit -> close_speaking
  speaking_gate* -> close_speaking -> finalize_gate* -> estimate_skills -> assemble_result -> END
  (* = interrupt; every gate also routes `cancel` -> cancel_attempt -> END; failures loop to finalize_gate)
"""

import inspect

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from agent.placement import finalize_nodes as fin
from agent.placement import objective_nodes as rl
from agent.placement import productive_nodes as ws
from agent.placement.state import PlacementContext, PlacementState


def _gate(name: str, expect: dict):
    """A human-in-the-loop pause. The resume value is the learner's validated action; only its
    type and the confirmation flag are traced, never learner text."""
    def gate(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
        action = interrupt({**expect, "item_id": state.get("current")})
        runtime.context.trace.emit("human_input", gate=name, action=action["type"],
                                   confirmed=action.get("confirmed"))
        return {"action": action}
    return gate


def _route(on: dict, stay: str):
    """Route a gate's action. A submit only passes the gate when explicitly confirmed."""
    def route(state: PlacementState) -> str:
        action = state["action"]
        kind = action["type"]
        if kind == "submit" and action.get("confirmed") is not True:
            return stay
        return on.get(kind, stay)
    return route


CANCELLED = {"phase": "cancelled", "current": None, "cluster": None}


def cancel_attempt(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
    runtime.context.trace.emit("attempt_cancelled", phase=state["phase"], confirmed=True)
    return dict(CANCELLED)


def _traced(name: str, node):
    """Emit one `node_completed` event per finished node (metadata only)."""
    def run(state: PlacementState, runtime: Runtime[PlacementContext]) -> dict:
        wants_runtime = "runtime" in inspect.signature(node).parameters
        update = node(state, runtime) if wants_runtime else node(state)
        runtime.context.trace.emit("node_completed", node=name, phase=update.get(
            "phase", state.get("phase")))
        return update
    return run


NODES = {
    "open_cluster": rl.open_cluster, "serve_item": rl.serve_item,
    "record_answer": rl.record_answer, "score_cluster": rl.score_cluster,
    "close_section": rl.close_section, "record_writing": ws.record_writing,
    "serve_speaking": ws.serve_speaking, "record_speaking": ws.record_speaking,
    "close_speaking": ws.close_speaking, "estimate_skills": fin.estimate_skills,
    "assemble_result": fin.assemble_result, "cancel_attempt": cancel_attempt,
}
GATES = {
    "await_answer": {"await": "answer"},
    "writing_gate": {"await": "submit_section", "skill": "writing"},
    "await_speaking": {"await": "answer"},
    "speaking_gate": {"await": "submit_section", "skill": "speaking"},
    "finalize_gate": {"await": "finalize"},
}


def build_graph(checkpointer):
    graph = StateGraph(PlacementState, context_schema=PlacementContext)
    for name, node in NODES.items():
        graph.add_node(name, _traced(name, node))
    for name, expect in GATES.items():
        graph.add_node(name, _gate(name, expect))
    cancel = "cancel_attempt"
    graph.add_edge(START, "open_cluster")
    graph.add_edge("open_cluster", "serve_item")
    graph.add_edge("serve_item", "await_answer")
    graph.add_conditional_edges("await_answer", _route(
        {"answer": "record_answer", "submit": "record_answer", "cancel": cancel}, "await_answer"),
        ["record_answer", "await_answer", cancel])
    graph.add_conditional_edges("record_answer", rl.after_record, {
        "next_item": "serve_item", "cluster_full": "score_cluster", "submitted": "score_cluster"})
    # The adaptive policy: the decision computed by code picks the edge.
    graph.add_conditional_edges("score_cluster", rl.after_decision, {
        "up": "open_cluster", "down": "open_cluster", "stay": "open_cluster",
        "stop": "close_section"})
    graph.add_conditional_edges("close_section", rl.after_close, {
        "listening": "open_cluster", "writing": "writing_gate"})
    graph.add_conditional_edges("writing_gate", _route(
        {"submit": "record_writing", "cancel": cancel}, "writing_gate"),
        ["record_writing", "writing_gate", cancel])
    graph.add_edge("record_writing", "serve_speaking")
    graph.add_conditional_edges("serve_speaking", ws.after_serve_speaking, {
        "question": "await_speaking", "all_answered": "speaking_gate"})
    graph.add_conditional_edges("await_speaking", _route(
        {"answer": "record_speaking", "submit": "close_speaking", "cancel": cancel},
        "await_speaking"), ["record_speaking", "close_speaking", "await_speaking", cancel])
    graph.add_edge("record_speaking", "serve_speaking")
    graph.add_conditional_edges("speaking_gate", _route(
        {"submit": "close_speaking", "cancel": cancel}, "speaking_gate"),
        ["close_speaking", "speaking_gate", cancel])
    graph.add_edge("close_speaking", "finalize_gate")
    graph.add_conditional_edges("finalize_gate", _route(
        {"finalize": "estimate_skills", "cancel": cancel}, "finalize_gate"),
        ["estimate_skills", "finalize_gate", cancel])
    graph.add_conditional_edges("estimate_skills", fin.after_estimates, {
        "estimated": "assemble_result", "failed": "finalize_gate"})
    graph.add_conditional_edges("assemble_result", fin.after_assemble, {
        "validated": END, "failed": "finalize_gate"})
    graph.add_edge(cancel, END)
    return graph.compile(checkpointer=checkpointer)
