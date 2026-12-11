"""UC-02 orchestration: validate -> claim -> save -> deterministic checks -> index check -> save -> agent run -> final assessment."""

import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from agent.config import ROOT
from agent.graph import AgentError
from agent.trace import Trace
from agent.writing.assemble import build_assessment
from agent.writing.bank import writing_bank_version, writing_get_item
from agent.writing.checks import check_plagiarism, check_relevance, count_words, load_corpus
from agent.writing.embedder import Embedder, LocalEmbedder
from agent.writing.essay_input import validate_essay
from agent.writing.graph import WritingAgent
from agent.writing.injection import detect_injection
from agent.writing.models import MIN_WORDS, WritingAttempt
from agent.writing.storage import AttemptDeleted, WritingStore
from agent.writing.vector_store import VectorStore

DEFAULT_INDEX = ROOT / "runtime" / "knowledge" / "writing_index.sqlite3"
_RUNNING: set[tuple[str, str]] = set()  # (store path, attempt id) with a run in flight
_RUNNING_LOCK = threading.Lock()


class AttemptBusy(ValueError):
    """A run for this attempt is already in flight (the claim was refused)."""


class WritingService:
    def __init__(self, model, store=None, index_path=None, corpus_path=None, embedder=None,
                 clock=None, trace_dir=None):
        self.store = store or WritingStore()
        self.index = VectorStore(index_path or DEFAULT_INDEX)
        self.corpus_path = corpus_path
        self.embedder: Embedder = embedder or LocalEmbedder()
        self.agent = WritingAgent(model, self.index, self.embedder)
        self.clock = clock or time.time
        self.trace_dir = trace_dir

    def _trace(self, attempt: WritingAttempt, callback) -> Trace:
        trace = Trace(self.trace_dir, callback)
        trace.defaults = {"prompt_version": self.agent.prompt_version,
                          "data_version": attempt.bank_version}
        trace.emit("run_started", use_case="UC02", data_version=attempt.bank_version,
                   task_type=attempt.bank_item["task_type"])
        attempt.run_ids.append(trace.run_id)
        return trace

    @contextmanager
    def _claim(self, attempt_id: str):
        """One run per attempt at a time; a crashed run leaves no claim behind.

        The claim is per-process (run a single uvicorn worker). The key uses the resolved path
        so two spellings of the same database file share one claim."""
        key = (os.path.normcase(str(Path(self.store.path).resolve())), attempt_id)
        with _RUNNING_LOCK:
            if key in _RUNNING:
                raise AttemptBusy("Bài này đang được chấm; hãy đợi lượt chấm hiện tại kết thúc.")
            _RUNNING.add(key)
        try:
            yield
        finally:
            with _RUNNING_LOCK:
                _RUNNING.discard(key)

    def assess(self, item_id: str, essay: str, callback=None) -> WritingAttempt:
        item = writing_get_item(item_id)
        essay = validate_essay(essay)
        attempt = WritingAttempt(
            attempt_id=uuid4().hex, item_id=item_id, bank_item=item, essay=essay,
            bank_version=writing_bank_version(item), created_at=self.clock(),
        )
        with self._claim(attempt.attempt_id):
            trace = self._trace(attempt, callback)
            self.store.create(attempt, trace)
            return self._run(attempt, trace)

    def retry(self, attempt_id: str, callback=None) -> WritingAttempt:
        with self._claim(attempt_id):
            attempt = self.store.get(attempt_id)
            if attempt.status == "completed":
                raise ValueError("Bài này đã được chấm xong.")
            return self._run(attempt, self._trace(attempt, callback))

    def _run(self, attempt: WritingAttempt, trace: Trace) -> WritingAttempt:
        try:
            if attempt.checks is None:  # a retry reuses the saved checks and only re-runs the model
                attempt.checks = self._deterministic_checks(attempt, trace)
            info = self.index.ensure_compatible(self.embedder.name, self.embedder.dim)
            attempt.status, attempt.error = "pending", None
            # Persist the essay and checks BEFORE the model call; a failure keeps them.
            self.store.save(attempt, trace)
            draft = self.agent.run(attempt.bank_item, attempt.essay, attempt.checks, trace)
            try:
                attempt.assessment = build_assessment(
                    attempt, draft, info["version"], trace.run_id, trace, self.index, self.embedder)
            except ValidationError:
                raise AgentError("Kết quả chấm không qua kiểm tra cuối. Bài đã lưu; có thể thử lại.") from None
            attempt.status = "completed"
            self.store.save(attempt, trace)
            trace.emit("run_completed", word_count=attempt.checks["word_count"],
                       flags=attempt.assessment["flags"],
                       overall_band=attempt.assessment["overall_band"])
            return attempt
        except Exception as error:
            if isinstance(error, AttemptDeleted):  # deleted mid-run: never write it back
                trace.emit("run_failed", error_type=type(error).__name__, recoverable=False)
                raise
            attempt.status = "failed"
            # Pydantic validation messages quote their input (the essay): keep only the type name.
            readable = (isinstance(error, RuntimeError)
                        or (isinstance(error, ValueError) and not isinstance(error, ValidationError)))
            attempt.error = (str(error)[:300] if readable
                             else f"Lỗi không xác định ({type(error).__name__}). Có thể thử lại.")
            trace.emit("run_failed", error_type=type(error).__name__, recoverable=True)
            try:
                self.store.save(attempt, trace)
            except AttemptDeleted:
                pass
            raise

    def _deterministic_checks(self, attempt: WritingAttempt, trace: Trace) -> dict:
        return deterministic_checks(attempt.bank_item, attempt.essay, trace, self.corpus_path,
                                    self.embedder)


def deterministic_checks(item: dict, essay: str, trace: Trace, corpus_path, embedder) -> dict:
    """Word count, plagiarism, relevance and injection, decided by code (traced as metadata).
    Also used by UC-09, which grades exam essays without storing a UC-02 attempt."""
    task_type = item["task_type"]
    words = count_words(essay)
    trace.emit("tool_completed", tool="count_words", result={"word_count": words})
    corpus, available = load_corpus(Path(corpus_path) if corpus_path else None)
    corpus = [d for d in corpus if d["task_type"] == task_type]
    plagiarism = check_plagiarism(essay, corpus)
    plagiarism["corpus_available"] = available
    trace.emit("tool_completed", tool="check_plagiarism", result={
        "score": plagiarism["score"], "flagged": plagiarism["flagged"],
        "corpus_available": available, "matched_docs": len(plagiarism["matches"])})
    relevance = check_relevance(item, essay, embedder)
    trace.emit("tool_completed", tool="check_relevance", result=relevance)
    injected = detect_injection(essay)
    trace.emit("tool_completed", tool="detect_injection", result={"detected": injected})
    if injected:
        trace.emit("guardrail", rule="candidate_essay_is_data", blocked=False)
    flags = [flag for flag, on in (
        ("under_length", words < MIN_WORDS[task_type]),
        ("off_topic", relevance["off_topic"]),
        ("possible_plagiarism", plagiarism["flagged"]),
        ("injection_detected", injected),
    ) if on]
    return {"word_count": words, "min_words": MIN_WORDS[task_type], "flags": flags,
            "plagiarism": {k: plagiarism[k] for k in ("score", "threshold", "flagged",
                                                       "corpus_available")},
            "relevance": relevance}
