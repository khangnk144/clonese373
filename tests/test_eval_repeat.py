"""--repeat K for the opt-in live evals, exercised offline with scripted flaky cases."""

import json
from itertools import count
from types import SimpleNamespace

import pytest

from agent.trace import Trace
from evals import live, placement_live, writing_essays, writing_live
from evals.repeat import first_difference, stability


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


def trace_of(directory, *steps):
    """A real Trace with one line per (event, tool) step; returns its rows."""
    trace = Trace(directory)
    for event, tool in steps:
        trace.emit(event, tool=tool)
    return trace.events


def test_identical_traces_have_no_difference_even_with_different_ids_and_times(tmp_path):
    steps = [("tool_completed", "load_skill"), ("tool_completed", "compute_band")]
    assert first_difference(trace_of(tmp_path, *steps), trace_of(tmp_path, *steps)) is None


def test_first_difference_names_the_event_and_the_run_and_seq_of_each_side(tmp_path):
    a = trace_of(tmp_path, ("run_started", None), ("tool_completed", "retrieve_descriptors"),
                 ("tool_completed", "compute_band"))
    b = trace_of(tmp_path, ("run_started", None), ("tool_completed", "compute_band"))
    diff = first_difference(a, b)
    assert diff["index"] == 1 and diff["differing_fields"] == ["tool"]
    assert diff["run_a"] == {"run_id": a[1]["run_id"], "seq": 1, "event": "tool_completed",
                             "tool": "retrieve_descriptors"}
    assert diff["run_b"]["run_id"] == b[1]["run_id"] and diff["run_b"]["tool"] == "compute_band"


def test_a_shorter_run_differs_where_it_stops(tmp_path):
    a = trace_of(tmp_path, ("run_started", None), ("run_completed", None))
    diff = first_difference(a, a[:1])
    assert diff["index"] == 1 and diff["run_b"] is None


def test_flaky_case_is_reported_unstable_with_the_step_where_runs_diverge(tmp_path):
    calls = count()

    def flaky(directory):  # passes on even calls, fails on odd ones, and the trace shows why
        fail = next(calls) % 2
        steps = [("run_started", None), ("tool_completed", "load_skill"),
                 ("validation_error" if fail else "final_validated", None)]
        return not fail, trace_of(directory, *steps)

    steady = [(True, trace_of(tmp_path, ("run_started", None))) for _ in range(2)]
    broken = [(False, trace_of(tmp_path, ("run_started", None))) for _ in range(2)]
    runs = {"flaky": [flaky(tmp_path), flaky(tmp_path)], "steady": steady, "broken": broken}
    result = stability(runs, 2)
    assert result["repeat"] == 2 and result["cases"] == 3
    assert result["passed_all_runs"] == 1 and result["pass_all_runs_rate"] == 0.333
    assert result["failed_every_run"] == ["broken"]
    (unstable,) = result["unstable_cases"]
    assert unstable["case"] == "flaky" and unstable["passed_runs"] == 1
    assert unstable["first_difference"]["index"] == 2
    assert unstable["first_difference"]["run_a"]["event"] == "final_validated"
    assert unstable["first_difference"]["run_b"]["event"] == "validation_error"
    assert unstable["first_difference"]["run_a"]["seq"] == 2


def test_repeat_must_be_a_positive_integer(capsys):
    with pytest.raises(SystemExit) as refused:
        writing_live.main(["--dry-run", "--repeat", "0"])
    assert refused.value.code == 2 and "must be at least 1" in capsys.readouterr().err


def test_writing_live_default_run_has_no_repeat_block(tmp_path):
    output = tmp_path / "once.json"
    with pytest.raises(SystemExit):
        writing_live.main(["--dry-run", "--output", str(output)])
    report = json.loads(output.read_text(encoding="utf-8"))
    assert "repeat" not in report and report["total"] == 6
    assert all("run" not in row for row in report["cases"])


def test_writing_live_dry_run_repeats_every_case_k_times(tmp_path, capsys):
    output = tmp_path / "three.json"
    with pytest.raises(SystemExit) as done:
        writing_live.main(["--dry-run", "--repeat", "3", "--output", str(output)])
    assert done.value.code == 0
    assert "repeat K=3: 6 case(s) x 3 runs = 18 runs" in capsys.readouterr().out
    text = output.read_text(encoding="utf-8")
    report = json.loads(text)
    assert report["total"] == 18 and report["passed"] == 18
    assert sorted({row["run"] for row in report["cases"]}) == [0, 1, 2]
    assert report["repeat"]["repeat"] == 3 and report["repeat"]["cases"] == 6
    assert report["repeat"]["pass_all_runs_rate"] == 1.0
    assert report["repeat"]["unstable_cases"] == [] and report["repeat"]["failed_every_run"] == []
    assert writing_essays.NORMAL_T2[:60] not in text


def test_placement_live_dry_run_repeat_runs_each_profile_k_times(tmp_path, monkeypatch):
    monkeypatch.setattr(placement_live, "PROFILES", placement_live.PROFILES[:2])
    output = tmp_path / "two.json"
    monkeypatch.setattr("sys.argv", ["placement_live", "--dry-run", "--repeat", "2",
                                     "--output", str(output)])
    placement_live.main()
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["repeat"]["repeat"] == 2 and report["repeat"]["cases"] == 2
    assert report["repeat"]["pass_all_runs_rate"] is not None
    assert report["repeat"]["unstable_cases"] == []  # scripted model: both runs identical
    keys = [(row["profile"], row["skill"]) for row in report["pairs"]]
    assert len(keys) == len(set(keys))  # headline pairs come from the first run only


def test_live_speaking_eval_reports_instability_from_trace_files(tmp_path, monkeypatch):
    """Wiring of evals.live with a scripted flaky run_case; the traces are real Trace files."""
    calls = count()
    traces = tmp_path / "runtime" / "traces"

    def flaky_run_case(name, settings):
        fail = next(calls) % 2
        trace = Trace(traces)
        trace.emit("run_started", use_case="UC03")
        trace.emit("validation_error" if fail else "final_validated")
        return {"case": name, "passed": not fail, "run_ids": [trace.run_id],
                "duration_seconds": 0.0}

    monkeypatch.setattr(live, "ROOT", tmp_path)
    monkeypatch.setattr(live, "run_case", flaky_run_case)
    monkeypatch.setattr(live.Settings, "load", classmethod(lambda cls: SimpleNamespace(model="m")))
    monkeypatch.setattr("sys.argv", ["live", "--case", "01_full_session", "--repeat", "2",
                                     "--workers", "1", "--output", "report.json"])
    with pytest.raises(SystemExit) as done:
        live.main()
    assert done.value.code == 1
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert [row["run"] for row in report["cases"]] == [0, 1] and report["total"] == 2
    (unstable,) = report["repeat"]["unstable_cases"]
    assert unstable["case"] == "01_full_session" and unstable["first_difference"]["index"] == 1
    assert report["repeat"]["pass_all_runs_rate"] == 0.0
