"""Shared `--repeat K` support for the opt-in live evals (K is declared before anything runs).

Each case runs K times. The report gets the share of cases that passed all K runs, the cases
whose outcome differed between runs, and for each of those the first trace event that differs
between a passing and a failing run. Trace events are metadata only, so comparing them leaks
no candidate text; the report names the event, tool, run_id and seq, never the values."""

import argparse

# Differ on every run for reasons that say nothing about the agent's behaviour.
VOLATILE = {"run_id", "seq", "timestamp", "case_id", "duration_ms", "latency_ms",
            "prompt_tokens", "completion_tokens", "cost_usd"}


def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def add_repeat_argument(parser):
    parser.add_argument("--repeat", type=positive_int, default=1, metavar="K",
                        help="run every case K times and report which cases are unstable "
                             "(default 1: a single run, nothing else changes)")


def declare(repeat, cases):
    """Print K and the number of runs before the first one starts."""
    if repeat > 1:
        print(f"repeat K={repeat}: {len(cases)} case(s) x {repeat} runs = {len(cases) * repeat} runs",
              flush=True)


def _signature(event):
    return {key: value for key, value in event.items() if key not in VOLATILE}


def _brief(event):
    return None if event is None else {key: event.get(key)
                                       for key in ("run_id", "seq", "event", "tool")}


def first_difference(events_a, events_b):
    """First position where two runs' traces differ, or None when they never do."""
    for index in range(max(len(events_a), len(events_b))):
        a = events_a[index] if index < len(events_a) else None
        b = events_b[index] if index < len(events_b) else None
        if a is None or b is None or _signature(a) != _signature(b):
            differing = sorted(k for k in set(a or {}) | set(b or {})
                               if k not in VOLATILE and (a or {}).get(k) != (b or {}).get(k))
            return {"index": index, "run_a": _brief(a), "run_b": _brief(b), "differing_fields": differing}
    return None


def stability(runs, repeat):
    """`runs`: {case: [(passed, trace_events), ...]} with `repeat` entries per case."""
    unstable, failing = [], []
    for case, results in runs.items():
        outcomes = {passed for passed, _ in results}
        if outcomes == {True, False}:
            good = next(events for passed, events in results if passed)
            bad = next(events for passed, events in results if not passed)
            unstable.append({"case": case, "passed_runs": sum(p for p, _ in results),
                             "first_difference": first_difference(good, bad)})
        elif outcomes == {False}:
            failing.append(case)
    stable_passes = sum(all(passed for passed, _ in results) for results in runs.values())
    return {"repeat": repeat, "cases": len(runs), "passed_all_runs": stable_passes,
            "pass_all_runs_rate": round(stable_passes / len(runs), 3) if runs else None,
            "unstable_cases": unstable, "failed_every_run": failing}
