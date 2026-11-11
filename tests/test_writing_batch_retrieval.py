"""retrieve_descriptors takes one batch of per-criterion requests (RAG filter per criterion)."""

import pytest

from agent.trace import Trace
from agent.writing.repair_hints import describe_validation_error
from agent.writing.tools import RetrieveArgs
from tests.test_writing_agent import CRITERIA, toolset

ALL = [{"criterion": name, "query": "q"} for name in CRITERIA]


def run(tmp_path, **arguments):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    arguments.setdefault("test_part", "writing_task2")
    return tools, trace, tools.execute("retrieve_descriptors", arguments, trace)


def test_one_call_returns_chunks_for_every_requested_criterion(tmp_path):
    tools, _, result = run(tmp_path, requests=ALL)
    assert [r["criterion"] for r in result["results"]] == list(CRITERIA)
    for entry in result["results"]:
        assert 1 <= len(entry["chunks"]) <= 3
        assert all(f":{entry['criterion']}:" in c["chunk_id"] for c in entry["chunks"])
    assert {c["criterion"] for c in tools.retrieved.values()} == set(CRITERIA)
    assert all(c["test_part"] == "writing_task2" for c in tools.retrieved.values())


def test_band_hint_restricts_the_chunks_of_that_criterion_only(tmp_path):
    _, _, result = run(tmp_path, requests=[
        {"criterion": "task_response", "query": "q", "band": 2},
        {"criterion": "lexical_resource", "query": "q"}], k=3)
    bands = {r["criterion"]: sorted(c["band"] for c in r["chunks"]) for r in result["results"]}
    assert bands["task_response"] == [1, 2, 3] and len(bands["lexical_resource"]) == 3


@pytest.mark.parametrize("arguments,message", [
    ({"requests": []}, "at least 1"),
    ({"requests": ALL + [{"criterion": "task_response", "query": "q"}]}, "at most 4"),
    ({"requests": [ALL[0], ALL[0]]}, "at most once"),
    ({"requests": ALL, "k": 4}, "less than or equal to 3"),
    ({"requests": [{"criterion": "task_response", "query": ""}]}, "at least 1"),
    ({"requests": [{"criterion": "task_response", "query": "q", "band": 0}]}, "greater than"),
    ({"requests": [{"criterion": "task_achievement", "query": "q"}]}, "không hợp lệ"),
    ({"test_part": "writing_task1", "requests": ALL}, "writing_task2"),
    ({"criterion": "task_response", "query": "q"}, "Field required"),  # the old single shape
])
def test_invalid_batches_are_rejected_and_remember_nothing(tmp_path, arguments, message):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    arguments = {"test_part": "writing_task2", **arguments}
    with pytest.raises(ValueError, match=message):
        tools.execute("retrieve_descriptors", arguments, trace)
    assert not tools.retrieved


def test_one_failing_request_leaves_no_partial_state(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    with pytest.raises(ValueError):
        tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
            ALL[0], {"criterion": "task_achievement", "query": "q"}]}, trace)
    assert not tools.retrieved


def test_trace_has_per_criterion_chunk_ids_and_query_lengths_only(tmp_path):
    secret = "SECRET ESSAY SENTENCE about peer feedback"
    _, trace, result = run(tmp_path, requests=[{"criterion": name, "query": secret}
                                               for name in CRITERIA])
    text = trace.path.read_text(encoding="utf-8")
    assert secret not in text and f'"query_chars": {len(secret)}' in text
    done = next(e for e in trace.events if e["event"] == "tool_completed")
    assert done["result"]["chunk_ids"] == {
        r["criterion"]: [c["chunk_id"] for c in r["chunks"]] for r in result["results"]}


def test_repair_message_for_the_old_shape_names_the_new_one_without_echoing_input():
    with pytest.raises(ValueError) as info:
        RetrieveArgs.model_validate({"test_part": "writing_task2", "criterion": "task_response",
                                     "query": "SECRET"})
    text = describe_validation_error(info.value)
    assert "requests" in text and "ONE call" in text and "SECRET" not in text


def test_a_later_failing_request_leaves_nothing_remembered(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    with pytest.raises(ValueError, match="query"):
        tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
            ALL[0], {"criterion": "lexical_resource", "query": "   "}]}, trace)
    assert tools.retrieved == {}


def test_extra_fields_are_not_echoed_and_an_empty_path_has_no_leading_colon():
    with pytest.raises(ValueError) as info:
        RetrieveArgs.model_validate({"test_part": "writing_task2", "requests": ALL,
                                     "SECRET_KEY": 1})
    text = describe_validation_error(info.value)
    assert "SECRET_KEY" not in text and "<extra field>" in text
    with pytest.raises(ValueError) as info:
        RetrieveArgs.model_validate({"test_part": "writing_task2",
                                     "requests": [ALL[0], ALL[0]]})
    assert not describe_validation_error(info.value).startswith(":")


def test_a_follow_up_call_adds_chunks_without_dropping_the_first(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": ALL}, trace)
    first = set(tools.retrieved)
    tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
        {"criterion": "task_response", "query": "adjacent", "band": 8}]}, trace)
    assert first < set(tools.retrieved)


def test_a_third_model_retrieve_is_rejected_but_the_follow_up_is_not(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    one = {"test_part": "writing_task2", "requests": [ALL[0]]}
    tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": ALL}, trace)
    tools.execute("retrieve_descriptors", one, trace)  # the optional follow-up
    seen = set(tools.retrieved)
    with pytest.raises(ValueError, match="at most one follow-up"):
        tools.execute("retrieve_descriptors", one, trace)
    assert set(tools.retrieved) == seen and tools.model_retrieves == 2


def test_rejected_calls_do_not_use_up_the_retrieve_allowance(tmp_path):
    tools, trace = toolset(tmp_path), Trace(tmp_path / "t")
    with pytest.raises(ValueError):
        tools.execute("retrieve_descriptors", {"test_part": "writing_task2", "requests": [
            {"criterion": "task_achievement", "query": "q"}]}, trace)
    assert tools.model_retrieves == 0
