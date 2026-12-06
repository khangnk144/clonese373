"""UC-10 orchestration over the report workflow: start, resume after reviews, publish.

One report per learner and ISO week (idempotent). Permissions are checked by the caller
(api/report_routes.py, scripts) before anything here runs; this layer only enforces the
workflow rules (nothing is published while a score is pending). Run one uvicorn worker: the
busy-claim is per process."""

import threading
import time
from datetime import date
from pathlib import Path
from uuid import uuid4

from agent.config import ROOT
from agent.reports.nodes import ReportContext, initial_state
from agent.reports.store import ReportStore
from agent.trace import Trace

TRACE_SUBDIR = "reports"
_BUSY: set[str] = set()
_BUSY_LOCK = threading.Lock()


class ReportBusy(RuntimeError):
    """Another request is already working on this report."""


class PublishRefused(RuntimeError):
    """`code`: not_ready | pending_review | stale_report."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _claim(key: str):
    class Claim:
        def __enter__(self):
            with _BUSY_LOCK:
                if key in _BUSY:
                    raise ReportBusy("Báo cáo đang được xử lý, vui lòng thử lại sau.")
                _BUSY.add(key)

        def __exit__(self, *exc):
            with _BUSY_LOCK:
                _BUSY.discard(key)
    return Claim()


def thread_config(report_id: str) -> dict:
    return {"configurable": {"thread_id": report_id}}


class ReportService:
    def __init__(self, store: ReportStore, progress, auth, *, model_factory=None,
                 clock=time.time, trace_dir: Path | None = None, catalog: dict | None = None,
                 compose_fn=None, graph=None):
        self.store, self.progress, self.auth = store, progress, auth
        self.model_factory, self.clock, self.catalog = model_factory, clock, catalog
        self.compose_fn = compose_fn
        self.trace_dir = (trace_dir or ROOT / "runtime" / "traces") / TRACE_SUBDIR
        self._graph = graph

    @property
    def graph(self):
        if self._graph is None:
            from agent.reports.workflow import build_graph

            self._graph = build_graph(self.store.checkpointer)
        return self._graph

    def _model(self):
        if self.model_factory is None:
            return None
        try:
            return self.model_factory()
        except ValueError:  # not configured: the template suggestions are used
            return None

    def _context(self, state) -> ReportContext:
        extra = {"compose": self.compose_fn} if self.compose_fn else {}
        return ReportContext(
            trace=Trace(self.trace_dir, run_id=state["meta"]["run_id"]), clock=self.clock,
            progress=self.progress, store=self.store, auth=self.auth, model=self._model(),
            catalog=self.catalog, **extra)

    def _run(self, report_id: str, value) -> dict:
        config = thread_config(report_id)
        state = value if isinstance(value, dict) else self.graph.get_state(config).values
        self.graph.invoke(value, config, context=self._context(state), durability="exit")
        return self.graph.get_state(config).values

    def paused_at(self, report_id: str) -> str | None:
        """Name of the gate the thread waits at, or None."""
        snap = self.graph.get_state(thread_config(report_id))
        return snap.next[0] if snap.next else None

    # ---- start / continue ----------------------------------------------------------------
    def start(self, learner_id: str, week_start: date, requested_by: str) -> tuple[bool, dict]:
        """Begin the workflow for learner+week. Returns (created, row). An existing report is
        returned unchanged, except a waiting one is continued and failed/empty ones restart."""
        week = week_start.isoformat()
        with _claim(f"{learner_id}:{week}"):
            row = self.store.find(learner_id, week)
            if row and row["status"] in ("failed", "empty_week", "processing"):
                self.store.delete(row["report_id"])
                row = None
            if row:
                if row["status"] == "awaiting_review":
                    self._resume_review(row["report_id"])
                return False, self.store.get(row["report_id"])
            klass = self.auth.class_of(learner_id) if self.auth else None
            report_id, run_id = f"rpt-{uuid4().hex[:16]}", uuid4().hex
            self.store.create(report_id, learner_id, klass.class_id if klass else None, week,
                              run_id)
            state = initial_state(report_id, run_id, learner_id,
                                  klass.class_id if klass else None, week, requested_by)
            Trace(self.trace_dir, run_id=run_id).emit(
                "run_started", use_case="UC10", report_id=report_id, week_start=week)
            self._guarded(report_id, state)
            return True, self.store.get(report_id)

    def _guarded(self, report_id: str, value) -> None:
        try:
            self._run(report_id, value)
        except Exception as exc:
            self.store.set_status(report_id, "failed", info={"error": type(exc).__name__})
            raise

    def _resume_review(self, report_id: str) -> bool:
        if self.paused_at(report_id) != "review_gate":
            return False
        from langgraph.types import Command

        self._guarded(report_id, Command(resume={"type": "reviewed"}))
        return True

    def resume_learner(self, learner_id: str) -> list[str]:
        """After a teacher decision: continue every report of this learner waiting for it.
        Returns the report ids that were resumed."""
        resumed = []
        for row in self.store.awaiting(learner_id):
            with _claim(f"{row['learner_id']}:{row['week_start']}"):
                if self._resume_review(row["report_id"]):
                    resumed.append(row["report_id"])
        return resumed

    # ---- publish -----------------------------------------------------------------------
    def publish(self, report_id: str, actor_id: str) -> dict:
        row = self.store.get(report_id)
        week_key = f"{row['learner_id']}:{row['week_start']}"
        with _claim(week_key):
            row = self.store.get(report_id)
            if row["status"] == "awaiting_review":
                raise PublishRefused("pending_review", "Còn điểm đang chờ giáo viên duyệt.")
            if row["status"] != "ready" or self.paused_at(report_id) != "publish_gate":
                raise PublishRefused("not_ready", "Báo cáo chưa sẵn sàng để xuất bản.")
            from langgraph.types import Command

            self._guarded(report_id, Command(resume={"type": "publish", "actor_id": actor_id}))
            after = self.store.get(report_id)
        if after["status"] == "awaiting_review":
            raise PublishRefused("pending_review", "Còn điểm đang chờ giáo viên duyệt.")
        if after["status"] != "published":
            raise PublishRefused("stale_report", "Số liệu vừa thay đổi; báo cáo được tạo lại, "
                                 "hãy kiểm tra rồi xuất bản lại.")
        return after

    def delete_learner(self, learner_id: str) -> int:
        return self.store.delete_learner(learner_id)
