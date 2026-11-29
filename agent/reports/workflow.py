"""UC-10 weekly report workflow as a LangGraph StateGraph with two human gates.

One report = one checkpointed thread (thread_id = report_id), same pattern as
agent/placement/graph.py. The gates pause with `interrupt()`; each HTTP call resumes a gate
once with `Command(resume=action)`. Nodes before a resumed gate are NOT run again.

  collect -> check_reviews --pending--> review_gate* -> (still pending: review_gate) | compose
  check_reviews --no data--> finish_empty -> END
  compose -> validate --ok--> publish_gate* -> publish -> END
  validate --mismatch--> compose (at most 2 repairs) | fail -> END
  publish --pending/stale--> review_gate | compose | fail
  (* = interrupt; node bodies live in agent/reports/nodes.py)
"""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from agent.reports import nodes
from agent.reports.nodes import ReportContext, ReportState


def _traced(name: str, node):
    """One `node_completed` event per finished node (metadata only)."""
    def run(state: ReportState, runtime: Runtime[ReportContext]) -> dict:
        update = node(state, runtime.context)
        runtime.context.trace.emit("node_completed", node=name,
                                   phase=update.get("phase", state.get("phase")))
        return update
    return run


def _gate(name: str, open_gate, resumed):
    """Interrupt once; `node_completed` is only emitted after the gate was resumed."""
    def gate(state: ReportState, runtime: Runtime[ReportContext]) -> dict:
        ctx = runtime.context
        action = interrupt(open_gate(state, ctx))
        update = resumed(state, ctx, action)
        ctx.trace.emit("node_completed", node=name, phase=update.get("phase"))
        return update
    return gate


def build_graph(checkpointer):
    graph = StateGraph(ReportState, context_schema=ReportContext)
    for name, node in nodes.NODES.items():
        graph.add_node(name, _traced(name, node))
    graph.add_node("review_gate", _gate("review_gate", nodes.review_gate_open,
                                        nodes.review_gate_resumed))
    graph.add_node("publish_gate", _gate("publish_gate", nodes.publish_gate_open,
                                         nodes.publish_gate_resumed))
    graph.add_edge(START, "collect")
    graph.add_edge("collect", "check_reviews")
    graph.add_conditional_edges("check_reviews", nodes.after_check, {
        "review_gate": "review_gate", "compose": "compose", "finish_empty": "finish_empty"})
    graph.add_conditional_edges("review_gate", nodes.after_review_gate, {
        "review_gate": "review_gate", "compose": "compose"})
    graph.add_conditional_edges("compose", nodes.after_compose, {
        "review_gate": "review_gate", "finish_empty": "finish_empty", "validate": "validate"})
    graph.add_conditional_edges("validate", nodes.after_validate, {
        "publish_gate": "publish_gate", "compose": "compose", "fail": "fail"})
    graph.add_conditional_edges("publish_gate", nodes.after_publish_gate, {
        "publish": "publish", "publish_gate": "publish_gate"})
    graph.add_conditional_edges("publish", nodes.after_publish, {
        "end": END, "review_gate": "review_gate", "compose": "compose", "fail": "fail"})
    graph.add_edge("finish_empty", END)
    graph.add_edge("fail", END)
    return graph.compile(checkpointer=checkpointer)
