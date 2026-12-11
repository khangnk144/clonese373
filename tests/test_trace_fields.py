import json
import os
import sys
import threading

import pytest

from agent.trace import CASE_ID_ENV, Trace
from evals import run as eval_run
from evals import writing_essays as essays
from evals.cases import full_session
from evals.fixtures import complete_session, make_service
from evals.writing_fixtures import ScriptedWritingModel, make_writing_service


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture(autouse=True)
def no_case_id(monkeypatch):
    monkeypatch.delenv(CASE_ID_ENV, raising=False)


def test_seq_counts_from_zero_per_run_and_never_repeats(tmp_path):
    first, second = Trace(tmp_path), Trace(tmp_path)
    for index in range(3):
        first.emit("a", index=index)
    second.emit("b")
    assert [r["seq"] for r in read_rows(first.path)] == [0, 1, 2]
    assert [r["seq"] for r in read_rows(second.path)] == [0]


def test_seq_continues_when_a_run_is_resumed_with_a_new_trace_object(tmp_path):
    Trace(tmp_path, run_id="run-x").emit("a")
    Trace(tmp_path, run_id="run-x").emit("b")
    Trace(tmp_path, run_id="run-x").emit("c")
    assert [r["seq"] for r in read_rows(tmp_path / "run-x.jsonl")] == [0, 1, 2]


def test_seq_is_monotonic_in_file_order_under_threads(tmp_path):
    trace = Trace(tmp_path)

    def work():
        for _ in range(25):
            trace.emit("tick")

    threads = [threading.Thread(target=work) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [r["seq"] for r in read_rows(trace.path)] == list(range(100))


def test_defaults_are_added_and_explicit_fields_win(tmp_path):
    trace = Trace(tmp_path)
    trace.defaults = {"prompt_version": "p1", "data_version": "d1"}
    trace.emit("a")
    trace.emit("b", prompt_version="p2")
    rows = read_rows(trace.path)
    assert [(r["prompt_version"], r["data_version"]) for r in rows] == [("p1", "d1"), ("p2", "d1")]


def test_case_id_only_when_the_runner_sets_it(tmp_path, monkeypatch):
    trace = Trace(tmp_path)
    trace.emit("a")
    monkeypatch.setenv(CASE_ID_ENV, "some_case")
    trace.emit("b")
    rows = read_rows(trace.path)
    assert "case_id" not in rows[0] and rows[1]["case_id"] == "some_case"


def test_speaking_run_carries_prompt_version_on_every_line(tmp_path):
    service, now = make_service(tmp_path)
    complete_session(service, now)
    rows = [r for p in (tmp_path / "traces").glob("*.jsonl") for r in read_rows(p)]
    assert rows and {r["prompt_version"] for r in rows} == {"speaking-v2.1"}
    for path in (tmp_path / "traces").glob("*.jsonl"):
        assert [r["seq"] for r in read_rows(path)] == list(range(len(read_rows(path))))


def test_writing_run_carries_prompt_and_data_version_on_every_line(tmp_path):
    service, _ = make_writing_service(tmp_path, ScriptedWritingModel())
    attempt = service.assess(essays.T2_ITEM, essays.NORMAL_T2)
    rows = [r for p in (tmp_path / "traces").glob("*.jsonl") for r in read_rows(p)]
    assert {r["prompt_version"] for r in rows} == {"writing-v1.3"}
    assert {r["data_version"] for r in rows} == {attempt.bank_version}
    assert not any(essays.NORMAL_T2[:60] in json.dumps(r) for r in rows)


def test_eval_runner_stamps_case_id_on_traces_of_a_real_case(tmp_path, monkeypatch):
    def traced_session(directory):
        full_session(directory)
        rows = [r for p in (directory / "traces").glob("*.jsonl") for r in read_rows(p)]
        assert rows and {r["case_id"] for r in rows} == {"wrapped_full_session"}
        return {"trace_rows": len(rows)}

    monkeypatch.setattr(eval_run, "CASES", [("wrapped_full_session", traced_session)])
    monkeypatch.setattr(sys, "argv", ["evals.run", "--all", "--output", str(tmp_path / "r.json")])
    with pytest.raises(SystemExit) as done:
        eval_run.main()
    report = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert done.value.code == 0 and report["cases"][0]["passed"]
    assert report["cases"][0]["metrics"]["trace_rows"] > 0
    assert CASE_ID_ENV not in os.environ
    assert report["git_commit"] is None or len(report["git_commit"]) == 40
    assert sorted(report["use_cases"]) == ["UC-01", "UC-02", "UC-03", "UC-06", "UC-07", "UC-09",
                                           "UC-10", "UC-11"]
