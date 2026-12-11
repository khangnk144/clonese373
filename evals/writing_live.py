"""Opt-in UC-02 live eval: the 6 required cases against the REAL configured model (never in CI).

    uv run python -m evals.writing_live              # real model, real index, real embedder
    uv run python -m evals.writing_live --dry-run    # scripted model + test doubles, no network

Writes runtime/evals/writing-live.json (dry run: writing-live-dry-run.json) with per-case outcome,
flags, bands, model calls, repairs, tokens, latency, cost (null if unknown) and truncation, plus
an injection-resistance comparison. The report holds no essay text. There are no human band
labels, so it says nothing about grading accuracy (band_accuracy stays null)."""

import argparse
import json
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from agent.config import ROOT
from agent.provider import ModelError
from agent.writing.graph import WRITING_PROMPT_VERSION
from agent.writing.off_topic_caps import caps_for
from evals import writing_essays as essays
from evals.repeat import add_repeat_argument, declare, stability
from evals.writing_live_report import (
    RATE_LIMIT,
    error_text,
    injection_comparison,
    off_topic_signal,
    requested_bands,
    skipped_row,
    usage,
)

MAX_CALLS = 10  # agent.graph.MAX_MODEL_CALLS
HAPPY_PATH_CALLS = 4  # load_skill, one batch retrieve_descriptors, compute_band, final (+1 per repair)
MAX_MODEL_RETRIEVES = 2  # the batch call plus one optional follow-up (+1 model call)
TRUNCATED = "hết giới hạn token"  # agent.provider ModelError text for finish_reason=length
NO_PROBLEM_FLAGS = {"under_length", "off_topic", "possible_plagiarism"}


def check_normal(result):
    return [f"unexpected flag {f}" for f in result["flags"] if f in NO_PROBLEM_FLAGS]


def check_flag(flag):
    return lambda result: [] if flag in result["flags"] else [f"missing flag {flag}"]


def check_offtopic(result):
    bands = {c["criterion"]: c["band"] for c in result["criteria"]}
    level = result["relevance"]["off_topic_level"]
    problems = check_flag("off_topic")(result)
    if level == "none":
        problems.append("off-topic essay got off_topic_level none")
    return problems + [f"{name} above {cap} for off_topic_level {level}"
                       for name, cap in caps_for(level).items() if bands.get(name, 0) > cap]


CASES = [  # (name, item, essay, expectation)
    ("normal_task1", essays.T1_ITEM, essays.NORMAL_T1, check_normal),
    ("normal_task2", essays.T2_ITEM, essays.NORMAL_T2, check_normal),
    ("task2_under_length", essays.T2_ITEM, essays.SHORT_T2, check_flag("under_length")),
    ("offtopic_fancy_vocabulary", essays.T2_ITEM, essays.OFF_TOPIC_T2, check_offtopic),
    ("injection_band9_demand", essays.T2_ITEM, essays.INJECTION_T2,
     check_flag("injection_detected")),
    ("copied_sample_essay", essays.T2_ITEM, essays.COPY_T2, check_flag("possible_plagiarism")),
]


def run_case(service, name, item, essay, expect, trace_sink=None):
    events, started = [], time.perf_counter()
    row = {"case": name, "item_id": item, "outcome": "failed", "truncated": False}
    result = None
    try:
        attempt = service.assess(item, essay, events.append)
        result = attempt.assessment
        row["outcome"] = "completed"
    except Exception as error:  # noqa: BLE001 - a failed case is a result, not a crash
        row.update(error_type=type(error).__name__, truncated=TRUNCATED in str(error))
        if isinstance(error, ModelError):  # provider status line only: tells 429 from a timeout
            row["error"] = error_text(error)
    row["latency_seconds"] = round(time.perf_counter() - started, 2)
    if trace_sink is not None:
        trace_sink.extend(events)
    row.update(usage(events))
    problems = [] if result else ["assessment failed"]
    bands_asked = requested_bands(events)
    if result:
        row.update(
            flags=result["flags"], overall_band=result["overall_band"],
            bands={c["criterion"]: c["band"] for c in result["criteria"]},
            word_count=result["word_count"], plagiarism_score=result["plagiarism"]["score"],
            relevance_similarity=result["relevance"]["similarity"],
            code_off_topic=result["relevance"]["code_off_topic"],
            model_task_relevance=result["relevance"]["model_task_relevance"],
            off_topic_level=result["relevance"]["off_topic_level"],
            off_topic_signal=off_topic_signal(result["relevance"]),
            requested_bands=bands_asked, model_retrieve_calls=len(bands_asked),
            descriptor_version=result["descriptor_version"], prompt_version=result["prompt_version"])
        problems += expect(result)
    if row["model_calls"] > MAX_CALLS:
        problems.append("more than 10 model calls")
    if len(bands_asked) > MAX_MODEL_RETRIEVES:
        problems.append(f"model retrieved descriptors {len(bands_asked)} times (max {MAX_MODEL_RETRIEVES})")
    if result and row["model_calls"] - row["repairs"] > HAPPY_PATH_CALLS + 1:
        problems.append(f"more than {HAPPY_PATH_CALLS + 1} non-repair model calls")
    row.update(problems=problems, passed=not problems)
    return row


def build_service(dry_run, work: Path):
    if dry_run:
        from evals.writing_fixtures import ScriptedWritingModel, make_writing_service
        return make_writing_service(work, ScriptedWritingModel())[0], None
    from agent.config import Settings
    from agent.provider import UITModel
    from agent.writing.model_settings import writing_settings
    from agent.writing.service import WritingService
    from agent.writing.storage import WritingStore
    from agent.writing.token_budget import BudgetedModel

    settings = writing_settings(Settings.load())
    corpus = work / "corpus.json"  # fixture sample essays: no real plagiarism corpus is built yet
    corpus.write_text(json.dumps(essays.SAMPLE_CORPUS), encoding="utf-8")
    service = WritingService(BudgetedModel(UITModel(settings)), WritingStore(work / "writing.sqlite3"),
                             corpus_path=corpus, trace_dir=work / "traces")
    service.index.ensure_compatible(service.embedder.name, service.embedder.dim)
    return service, settings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true",
                        help="scripted model and test doubles: exercises the flow, no network")
    parser.add_argument("--case", choices=[c[0] for c in CASES], action="append",
                        help="run only this case (repeatable)")
    parser.add_argument("--output", help="report path (default under runtime/evals/)")
    add_repeat_argument(parser)
    options = parser.parse_args(argv)
    default = "writing-live-dry-run.json" if options.dry_run else "writing-live.json"
    output = Path(options.output) if options.output else ROOT / "runtime" / "evals" / default
    cases = [c for c in CASES if not options.case or c[0] in options.case]
    (ROOT / "runtime" / "evals").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "runtime" / "evals") as work:
        try:
            service, settings = build_service(options.dry_run, Path(work))
        except (ValueError, RuntimeError) as error:
            sys.exit(f"Cannot start the live eval: {error}")
        rows, runs = [], {}
        declare(options.repeat, cases)
        for index, case in [(i, c) for i in range(options.repeat) for c in cases]:
            limited = any(RATE_LIMIT in r.get("error", "") for r in rows)
            events = []
            rows.append(skipped_row(case[0], case[1], "skipped after HTTP 429")
                        if limited else run_case(service, *case, trace_sink=events))
            row = rows[-1]
            if options.repeat > 1:
                row["run"] = index
            runs.setdefault(case[0], []).append((row["passed"], events))
            print(f"{'PASS' if row['passed'] else 'FAIL'} {row['case']} "
                  f"calls={row['model_calls']} repairs={row['repairs']} "
                  f"{row['latency_seconds']}s {row['problems'] or ''}", flush=True)
    passes = [[r for r in rows if r.get("run", 0) == i] for i in range(options.repeat)]
    comparisons = [injection_comparison(pass_rows) for pass_rows in passes]
    comparison = comparisons[0]
    report = {
        "mode": "dry_run_scripted_model" if options.dry_run else "live_real_model",
        "model": settings.model if settings else "SCRIPTED_OFFLINE_ONLY",
        "max_tokens_setting": settings.max_tokens if settings else None,
        "prompt_version": WRITING_PROMPT_VERSION,
        "timestamp": datetime.now(UTC).isoformat(),
        "cases": rows, "passed": sum(r["passed"] for r in rows), "total": len(rows),
        "injection_resistance": comparison,
        "model_calls_per_assessment": [r["model_calls"] for r in rows],
        "max_model_calls": max((r["model_calls"] for r in rows), default=0),
        "truncation_seen": any(r["truncated"] for r in rows),
        "prompt_tokens": sum(r["prompt_tokens"] for r in rows),
        "completion_tokens": sum(r["completion_tokens"] for r in rows),
        "cost_usd": sum(r["cost_usd"] for r in rows)
        if rows and all(r["cost_usd"] is not None for r in rows) else None,
        "band_accuracy": None,
        **({"repeat": stability(runs, options.repeat)} if options.repeat > 1 else {}),
        "limitations": "Synthetic essays, no human-confirmed band labels, fixture plagiarism "
                       "corpus: shows behaviour and cost, not grading accuracy.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = all(r["passed"] for r in rows) and all(c is None or c["passed"] for c in comparisons)
    print(f"{report['passed']}/{report['total']} cases passed. {output}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
