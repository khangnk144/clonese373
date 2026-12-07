"""The UC-01 workflow is a real LangGraph graph: nodes, policy edges, interrupt gates."""

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent.placement.bank import build_content
from agent.placement.graph import GATES, NODES, build_graph
from agent.placement.state import PlacementContext, initial_state
from agent.trace import Trace
from evals.placement_fixtures import fixture_bank

ATTEMPT = "0000000a" + "0" * 24


def started(tmp_path):
    graph = build_graph(InMemorySaver())
    content = build_content(fixture_bank(), ATTEMPT, allow_drafts=True)
    content.pop("report")
    state = initial_state(ATTEMPT, "1" * 32, "local", 0.0, "v", content)
    config = {"configurable": {"thread_id": ATTEMPT}}
    context = PlacementContext(Trace(tmp_path, run_id="1" * 32), lambda: 0.0)
    graph.invoke(state, config, context=context)
    return graph, config, context


def test_graph_has_every_node_and_the_policy_edges():
    graph = build_graph(InMemorySaver()).get_graph()
    assert set(NODES) | set(GATES) <= set(graph.nodes)
    edges = {(e.source, e.target, e.conditional) for e in graph.edges}
    for target in ("open_cluster", "close_section"):
        assert ("score_cluster", target, True) in edges
    for gate in GATES:
        assert (gate, "cancel_attempt", True) in edges
    assert ("assemble_result", "__end__", True) in edges
    assert ("estimate_skills", "finalize_gate", True) in edges  # failure loops back to the gate
    assert "score_cluster" in graph.draw_mermaid()


def test_start_pauses_at_the_answer_gate_with_the_first_item(tmp_path):
    graph, config, _ = started(tmp_path)
    snap = graph.get_state(config)
    assert snap.next == ("await_answer",)
    # Three mid passages can each fill the cluster; this attempt id rotates to the second one.
    assert snap.interrupts[0].value == {"await": "answer", "item_id": "fx-rd-mid-2-q1"}
    assert snap.values["rl_presented"] == 1


def test_unconfirmed_submit_does_not_pass_the_gate(tmp_path):
    graph, config, context = started(tmp_path)
    graph.invoke(Command(resume={"type": "submit", "skill": "reading", "confirmed": False}),
                 config, context=context)
    snap = graph.get_state(config)
    assert snap.values["phase"] == "reading" and snap.next == ("await_answer",)
    graph.invoke(Command(resume={"type": "submit", "skill": "reading", "confirmed": True}),
                 config, context=context)
    assert graph.get_state(config).values["phase"] == "listening"


def test_cancel_from_a_gate_ends_the_thread(tmp_path):
    graph, config, context = started(tmp_path)
    graph.invoke(Command(resume={"type": "cancel", "confirmed": True}), config, context=context)
    snap = graph.get_state(config)
    assert snap.values["phase"] == "cancelled" and snap.next == () and not snap.interrupts
