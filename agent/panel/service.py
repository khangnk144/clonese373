"""UC-07 orchestration: checks once in code -> two independent examiners -> disagreement rule ->
(moderator) -> final / escalation -> save + coordination trace.

`on_result(result: PanelResult)` is called once per finished run that is not `failed`
(consensus, moderated, escalated_to_teacher) — the integration point for UC-10 score recording.
`owner_hook(run_id: str)` is called right after the run row is created (ownership wiring)."""

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from pydantic import ValidationError

from agent.config import ROOT
from agent.panel import trace_events as tev
from agent.panel.deterministic import run_checks
from agent.panel.independence import RecordingModel, assert_independent, messages_sha256
from agent.panel.injection import detect_moderator_injection
from agent.panel.models import (
    CostSummary,
    ExaminerResult,
    PanelResult,
    PanelRun,
    Provisional,
    Usage,
)
from agent.panel.moderator import ModeratorAgent
from agent.panel.roles import (
    EXAMINER_IDS,
    EXAMINER_PROMPT_VERSIONS,
    MODERATOR_PROMPT_VERSION,
    PERSONAS,
    allowed_tools,
    check_permission_table,
    role_key,
)
from agent.panel.rules import (
    consensus_bands,
    decide_escalation,
    manipulation_suspected,
    measure_disagreement,
    overall_from,
    should_call_moderator,
)
from agent.panel.storage import PanelStore, RunDeleted
from agent.trace import Trace
from agent.writing.bank import writing_bank_version, writing_get_item
from agent.writing.embedder import Embedder, LocalEmbedder
from agent.writing.essay_input import validate_essay
from agent.writing.vector_store import VectorStore

log = logging.getLogger("uvicorn.error")
DEFAULT_INDEX = ROOT / "runtime" / "knowledge" / "writing_index.sqlite3"


@dataclass
class _Examined:
    result: ExaminerResult
    recorder: RecordingModel
    assessment: dict = field(repr=False)


def usage_from(events: list[dict], latency_ms: int) -> Usage:
    """Sum model_completed events of one sub-run (tokens/cost are None when unreported)."""
    done = [e for e in events if e["event"] == "model_completed"]

    def total(key):
        values = [e.get(key) for e in done if e.get(key) is not None]
        return sum(values) if values else None

    return Usage(calls=len(done), prompt_tokens=total("prompt_tokens"),
                 completion_tokens=total("completion_tokens"), cost_usd=total("cost_usd"),
                 latency_ms=latency_ms)


def model_name_of(events: list[dict], model) -> str:
    for event in events:
        if event["event"] == "model_completed" and event.get("model"):
            return str(event["model"])
    inner = getattr(model, "model", model)
    name = getattr(getattr(inner, "settings", None), "model", None)
    return str(name) if name else "unknown"


def safe_error(error: Exception) -> str:
    readable = (isinstance(error, RuntimeError)
                or (isinstance(error, ValueError) and not isinstance(error, ValidationError)))
    return str(error)[:300] if readable else (
        f"Lỗi không xác định ({type(error).__name__}). Có thể chạy lại.")


class PanelService:
    def __init__(self, model_factories: dict, store: PanelStore | None = None, index_path=None,
                 corpus_path=None, embedder: Embedder | None = None, clock=None, trace_dir=None,
                 on_result=None, owner_hook=None, agent_factory=None, assembler=None,
                 checks_runner=None, parallel: bool | None = None):
        """`model_factories`: {"A": callable, "B": callable, "moderator": callable}, each returning
        a model with `complete(messages, trace, ...)`. `agent_factory(examiner_id, model)` and
        `assembler(...)` / `checks_runner(...)` are test seams; the defaults are the UC-02
        WritingAgent / build_assessment (imported lazily so the pure logic can be unit-tested
        without LangGraph)."""
        check_permission_table()
        missing = {*EXAMINER_IDS, "moderator"} - set(model_factories)
        if missing:
            raise ValueError(f"Thiếu model factory cho: {sorted(missing)}")
        self.model_factories = model_factories
        self.store = store or PanelStore()
        self.index = VectorStore(index_path or DEFAULT_INDEX)
        self.corpus_path = corpus_path
        self.embedder: Embedder = embedder or LocalEmbedder()
        self.clock = clock or time.time
        self.trace_dir = trace_dir
        self.on_result = on_result
        self.owner_hook = owner_hook
        self.agent_factory = agent_factory or self._default_agent
        self.assembler = assembler or self._default_assembler
        self.checks_runner = checks_runner or run_checks
        self.parallel = (os.getenv("PANEL_PARALLEL", "1") != "0") if parallel is None else parallel

    @classmethod
    def from_models(cls, model_a, model_b, moderator_model, **kwargs):
        """Convenience for tests/evals: three ready model objects."""
        return cls({"A": lambda: model_a, "B": lambda: model_b,
                    "moderator": lambda: moderator_model}, **kwargs)

    # ---- defaults (lazy imports keep LangGraph out of the pure modules) ----
    def _default_agent(self, examiner_id: str, model):
        from agent.writing.graph import WritingAgent

        return WritingAgent(
            model, self.index, self.embedder, persona=PERSONAS[examiner_id],
            prompt_version=EXAMINER_PROMPT_VERSIONS[examiner_id],
            allowed_tools=allowed_tools(role_key(examiner_id)))

    @staticmethod
    def _default_assembler(attempt, draft, descriptor_version, run_id, trace, store, embedder):
        from agent.writing.assemble import build_assessment

        return build_assessment(attempt, draft, descriptor_version, run_id, trace, store,
                                embedder)

    # ---- public API ----
    def run(self, item_id: str, essay: str, callback=None,
            from_attempt_id: str | None = None) -> PanelRun:
        item = writing_get_item(item_id)
        essay = validate_essay(essay)
        trace = Trace(self.trace_dir, callback)
        trace.defaults = {"data_version": writing_bank_version(item)}
        run = PanelRun(run_id=trace.run_id, item_id=item_id, bank_item=item, essay=essay,
                       bank_version=writing_bank_version(item), created_at=self.clock(),
                       from_attempt_id=from_attempt_id)
        self.store.create(run)
        if self.owner_hook:
            self.owner_hook(run.run_id)
        started = time.perf_counter()
        results: dict = {}
        try:
            return self._run(run, trace, started, results)
        except Exception as error:
            if isinstance(error, RunDeleted):
                tev.emit(trace, "panel_failed", error_type=type(error).__name__,
                         recoverable=False)
                raise
            run.status, run.error = "failed", safe_error(error)
            run.result = PanelResult(
                run_id=run.run_id, item_id=item_id, task_type=item["task_type"], status="failed",
                examiners=list(results.values()), error=run.error)
            tev.emit(trace, "panel_failed", error_type=type(error).__name__, recoverable=True)
            try:
                self.store.save(run)
            except RunDeleted:
                pass
            raise

    # ---- pipeline ----
    def _run(self, run: PanelRun, trace: Trace, started: float, results: dict) -> PanelRun:
        item, essay = run.bank_item, run.essay
        tev.emit(trace, "panel_started", use_case="UC07", item_id=run.item_id,
                 task_type=item["task_type"], bank_version=run.bank_version,
                 from_attempt_id=run.from_attempt_id)
        info = self.index.ensure_compatible(self.embedder.name, self.embedder.dim)
        run.checks = self.checks_runner(item, essay, self.corpus_path, self.embedder)
        self.store.save(run)
        tev.emit(trace, "checks_completed", word_count=run.checks["word_count"],
                 flags=run.checks["flags"])

        examined = self._run_examiners(run, trace, info["version"], results)
        a, b = examined["A"], examined["B"]
        digests = assert_independent(a.recorder, b.recorder, a.assessment, b.assessment)
        tev.emit(trace, "independence_verified", input_sha256_a=digests["A"],
                 input_sha256_b=digests["B"], user_message_sha256=digests["user_message"],
                 same_user_message=True, a_output_in_b_input=False, b_output_in_a_input=False)

        bands_a = a.result.criteria_bands
        bands_b = b.result.criteria_bands
        disagreement = measure_disagreement(
            a.result.overall_band, b.result.overall_band, bands_a, bands_b,
            a.result.off_topic_signal, b.result.off_topic_signal)
        tev.emit(trace, "disagreement", overall_diff=disagreement.overall_diff,
                 max_criterion_diff=disagreement.max_criterion_diff,
                 triggered=disagreement.triggered, reasons=disagreement.reasons,
                 off_topic_disagreement=disagreement.off_topic_disagreement)

        moderator = None
        called = should_call_moderator(disagreement)
        tev.emit(trace, "moderator_called", called=called,
                 reason=",".join(disagreement.reasons) if called else "within_threshold")
        if called:
            moderator = self._run_moderator(run, trace, a, b)

        manipulation = bool(
            moderator and moderator.valid and moderator.final_bands is not None
            and manipulation_suspected(moderator.final_bands, bands_a, bands_b,
                                       detect_moderator_injection(essay)))
        escalation = decide_escalation(
            disagreement, moderator_called=called,
            moderator_valid=moderator.valid if moderator else True,
            moderator_decision=moderator.decision if moderator else None,
            manipulation=manipulation)

        flags = list(dict.fromkeys(
            [*run.checks["flags"], *a.assessment["flags"], *b.assessment["flags"]]))
        if moderator and moderator.out_of_range:
            flags.append("moderator_out_of_range")
        final_bands = final_overall = final_source = provisional = None
        if escalation:
            status = "escalated_to_teacher"
            tev.emit(trace, "escalated", code=escalation.code)
            provisional = Provisional(
                examiner_a={"overall_band": a.result.overall_band, "criteria": bands_a},
                examiner_b={"overall_band": b.result.overall_band, "criteria": bands_b},
                moderator=({"overall_band": moderator.final_overall,
                            "criteria": moderator.final_bands}
                           if moderator and moderator.valid and moderator.final_bands else None))
        elif moderator:
            status, final_source = "moderated", "moderator"
            final_bands, final_overall = moderator.final_bands, moderator.final_overall
        else:
            status, final_source = "consensus", "consensus_mean"
            final_bands = consensus_bands(bands_a, bands_b)
            final_overall = overall_from(final_bands)

        per_call = {"examiner_a": a.result.usage, "examiner_b": b.result.usage}
        if moderator:
            per_call["moderator"] = moderator.usage
        wall_ms = round((time.perf_counter() - started) * 1000)
        run.result = PanelResult(
            run_id=run.run_id, item_id=run.item_id, task_type=item["task_type"], status=status,
            examiners=[a.result, b.result], disagreement=disagreement, moderator_called=called,
            moderator=moderator, final_bands=final_bands, final_overall=final_overall,
            final_source=final_source, escalation=escalation, provisional=provisional,
            needs_teacher_review=escalation is not None, flags=flags,
            cost=cost_summary(per_call, wall_ms))
        run.status, run.error = status, None
        self.store.save(run)
        tev.emit(trace, "panel_final", status=status, final_overall=final_overall,
                 final_bands=final_bands, needs_teacher_review=escalation is not None,
                 wall_ms=wall_ms, estimated_usd=run.result.cost.estimated_usd,
                 calls=run.result.cost.calls)
        self._notify(run.result, trace)
        return run

    def _notify(self, result: PanelResult, trace: Trace) -> None:
        if not self.on_result:
            return
        try:
            self.on_result(result)
        except Exception as error:  # noqa: BLE001 - recording a score must not lose the result
            log.exception("panel on_result callback failed")
            tev.emit(trace, "on_result_failed", error_type=type(error).__name__)

    def _run_examiners(self, run: PanelRun, trace: Trace, descriptor_version: str,
                       results: dict) -> dict:
        item, essay, checks = run.bank_item, run.essay, run.checks
        attempt = _attempt_like(run)
        jobs = {}
        for examiner_id in EXAMINER_IDS:
            recorder = RecordingModel(self.model_factories[examiner_id]())
            agent = self.agent_factory(examiner_id, recorder)
            expected = None
            if hasattr(agent, "initial_messages"):
                expected = messages_sha256(agent.initial_messages(item, essay, checks))
            sub = Trace(self.trace_dir)
            tev.emit(trace, "examiner_started", examiner=examiner_id,
                     role=role_key(examiner_id),
                     model=model_name_of([], recorder.model),
                     prompt_version=EXAMINER_PROMPT_VERSIONS[examiner_id],
                     input_sha256=expected, examiner_run_id=sub.run_id)
            jobs[examiner_id] = (recorder, agent, sub, expected)

        def work(examiner_id):
            recorder, agent, sub, expected = jobs[examiner_id]
            began = time.perf_counter()
            draft = agent.run(item, essay, checks, sub)
            assessment = self.assembler(attempt, draft, descriptor_version, sub.run_id, sub,
                                        self.index, self.embedder)
            assessment["prompt_version"] = EXAMINER_PROMPT_VERSIONS[examiner_id]
            return assessment, round((time.perf_counter() - began) * 1000)

        outcomes, errors = {}, []
        if self.parallel:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = {i: pool.submit(work, i) for i in EXAMINER_IDS}
            for i, future in futures.items():
                try:
                    outcomes[i] = future.result()
                except Exception as error:  # noqa: BLE001 - re-raised below, first error wins
                    errors.append(error)
        else:
            for i in EXAMINER_IDS:
                try:
                    outcomes[i] = work(i)
                except Exception as error:  # noqa: BLE001
                    errors.append(error)
        examined = {}
        for i in EXAMINER_IDS:
            if i not in outcomes:
                continue
            recorder, _, sub, expected = jobs[i]
            assessment, latency = outcomes[i]
            actual = recorder.input_sha256()
            if expected is not None and expected != actual:
                raise RuntimeError("Input thực tế của giám khảo khác input đã băm trước.")
            bands = {c["criterion"]: c["band"] for c in assessment["criteria"]}
            usage = usage_from(sub.events, latency)
            model = model_name_of(sub.events, recorder.model)
            stored = {k: v for k, v in assessment.items() if k != "essay"}
            result = ExaminerResult(
                examiner_id=i, role=role_key(i), model=model,
                prompt_version=EXAMINER_PROMPT_VERSIONS[i], input_sha256=actual,
                user_input_sha256=recorder.user_input_sha256(), run_id=sub.run_id,
                overall_band=assessment["overall_band"], criteria_bands=bands,
                off_topic_signal=assessment["relevance"]["model_task_relevance"] == "off_topic",
                usage=usage, assessment=stored)
            results[i] = result
            examined[i] = _Examined(result, recorder, stored)
            tev.emit(trace, "examiner_completed", examiner=i, model=model,
                     prompt_version=result.prompt_version, input_sha256=actual,
                     examiner_run_id=sub.run_id, overall=result.overall_band, criteria=bands,
                     calls=usage.calls, prompt_tokens=usage.prompt_tokens,
                     completion_tokens=usage.completion_tokens, cost_usd=usage.cost_usd,
                     latency_ms=usage.latency_ms, off_topic_signal=result.off_topic_signal)
        if errors:
            raise errors[0]
        return examined

    def _run_moderator(self, run: PanelRun, trace: Trace, a: _Examined, b: _Examined):
        model = self.model_factories["moderator"]()
        sub = Trace(self.trace_dir)
        tev.emit(trace, "moderator_started", model=model_name_of([], model),
                 prompt_version=MODERATOR_PROMPT_VERSION, moderator_run_id=sub.run_id)
        began = time.perf_counter()
        output = ModeratorAgent(model).run(
            run.bank_item, run.essay, run.checks, a.assessment, b.assessment, sub)
        latency = round((time.perf_counter() - began) * 1000)
        output = output.model_copy(update={
            "usage": usage_from(sub.events, latency), "model": model_name_of(sub.events, model)})
        usage = output.usage
        tev.emit(trace, "moderator_completed", decision=output.decision, valid=output.valid,
                 repairs=output.repairs, final_bands=output.final_bands,
                 final_overall=output.final_overall, out_of_range=output.out_of_range,
                 cited=[f"{c.examiner}:{c.criterion}:{c.evidence_index}" for c in output.citations],
                 calls=usage.calls, prompt_tokens=usage.prompt_tokens,
                 completion_tokens=usage.completion_tokens, cost_usd=usage.cost_usd,
                 latency_ms=latency, model=output.model)
        return output


def cost_summary(per_call: dict[str, Usage], wall_ms: int) -> CostSummary:
    usages = list(per_call.values())

    def total(key):
        values = [getattr(u, key) for u in usages if getattr(u, key) is not None]
        return sum(values) if values else None

    return CostSummary(calls=sum(u.calls for u in usages), prompt_tokens=total("prompt_tokens"),
                       completion_tokens=total("completion_tokens"),
                       estimated_usd=total("cost_usd"), wall_ms=wall_ms, per_call=per_call)


def _attempt_like(run: PanelRun):
    """`build_assessment` reads bank_item/essay/checks/bank_version from an attempt object."""
    from types import SimpleNamespace

    return SimpleNamespace(bank_item=run.bank_item, essay=run.essay, checks=run.checks,
                           bank_version=run.bank_version)


