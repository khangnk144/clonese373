"""HTTP layer over SpeakingService. Contract: docs/web-api.md. No exam logic lives here."""

import json
import logging
import os
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent.audit import AuditLog
from agent.auth.models import Principal
from agent.auth.store import AuthStore
from agent.bank import load_bank
from agent.config import ROOT, Settings
from agent.graph import AgentError
from agent.lazy import Lazy
from agent.mock_exam import ExamStore
from agent.mock_writing import MockWritingGrader
from agent.panel.model_config import default_model_factories
from agent.panel.service import PanelService
from agent.panel.storage import PanelStore
from agent.placement.service import PlacementService
from agent.placement.storage import PlacementStore
from agent.progress.hooks import exam_gradebook_for, record_speaking_session
from agent.progress.store import ProgressStore
from agent.progress.view_masking import mask_session_view, mask_trace_rows
from agent.provider import ModelError, UITModel
from agent.reports.service import ReportService
from agent.reports.store import ReportStore
from agent.reports.submission import Sources
from agent.service import SpeakingService
from agent.srs.intake import speaking_lexis_candidates
from agent.srs.store import SrsStore
from agent.storage import Store
from agent.writing.embedder import LocalEmbedder
from agent.writing.model_settings import writing_settings
from agent.writing.service import DEFAULT_INDEX as DEFAULT_WRITING_INDEX
from agent.writing.service import WritingService
from agent.writing.storage import WritingStore
from agent.writing.token_budget import BudgetedModel
from api.auth import (
    audit_denied,
    env_auth_required,
    forget_owner,
    gate,
    learner_principal,
    owned_ids,
    register_owner,
)
from api.auth_routes import build_router as build_auth_router
from api.dashboard_routes import build_router as build_dashboard_router
from api.lookup import Ambiguous, Busy, NotFound, read_trace, resolve_session_id
from api.me_routes import build_router as build_me_router
from api.panel_routes import ConfigError as PanelConfigError
from api.panel_routes import build_router as build_panel_router
from api.placement_routes import build_router as build_placement_router
from api.progress_hooks import find_record, make_panel_hooks, record_safely
from api.report_routes import build_router as build_report_router
from api.session_import import load_upload
from api.speech_routes import build_router as build_speech_router
from api.srs_routes import build_router as build_srs_router
from api.views import bank_view, session_code, session_summary, session_view
from api.writing_routes import ConfigError as WritingConfigError
from api.writing_routes import build_router as build_writing_router

DESCRIPTORS = ROOT / "runtime" / "knowledge" / "descriptors.json"
WEB_DIST = ROOT / "web" / "dist"
BUSY = "Phiên đang được agent xử lý, vui lòng đợi."
log = logging.getLogger("uvicorn.error")


class ConfigError(RuntimeError):
    """Model credentials/config missing: the API cannot reach the agent."""


class CreateBody(BaseModel):
    item_id: str
    mode: str = "full"


class AnswerBody(BaseModel):
    text: str


def error(status, detail, **extra):
    return JSONResponse({"detail": detail, **extra}, status_code=status)


def create_app(service_factory=None, store=None, trace_dir: Path | None = None, clock=None,
               allowed_hosts=("127.0.0.1", "localhost"), srs_store=None,
               srs_model_factory=None, writing_service_factory=None, writing_store=None,
               writing_index_path: Path | None = None, placement_service_factory=None,
               auth_store=None, audit_log=None, progress_store=None, auth_required=None,
               exam_store_factory=None,
               panel_service_factory=None, panel_store=None, mock_recovery_interval=60.0,
               report_store=None, report_service_factory=None, report_model_factory=None,
               mock_writing_grader=None, speech_transcriber_factory=None):
    """`service_factory`/`store`/`trace_dir`/`clock` let tests inject offline doubles; the
    store given here must be the one the factory's service writes to. `mock_writing_grader`
    replaces the UC-09 Writing grader (agent.mock_writing.MockWritingGrader).

    `auth_required=None` reads env AUTH_REQUIRED (default on). Off: every request is the local
    learner and no ownership is enforced. The auth/audit/progress stores open on first use."""
    store = store or Store()
    clock = clock or time.time
    if auth_required is None:
        auth_required = env_auth_required()
    app = FastAPI(title="IELTS Speaking practice API", dependencies=[Depends(gate)])
    app.state.auth_required = bool(auth_required)
    app.state.auth = auth_store or Lazy(AuthStore)
    app.state.audit = audit_log or Lazy(AuditLog)
    app.state.progress = progress_store or Lazy(ProgressStore)
    exam_stores = {}

    def default_exam_store():
        if "store" not in exam_stores:  # one store (and one retention purge) per app
            exam_stores["store"] = ExamStore(trace_dir=trace_dir)
        return exam_stores["store"]

    make_exam_store = exam_store_factory or default_exam_store
    # Scores are recorded when auth is on or a store was injected (never silently in no-auth runs).
    app.state.progress_explicit = progress_store is not None
    # Local single-user server: refusing foreign Host headers blocks DNS-rebinding from web pages.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))
    locks, guard = {}, threading.Lock()

    @contextmanager
    def claim(session_id):
        """One agent step per session at a time; a concurrent request is refused, not queued."""
        with guard:
            lock = locks.setdefault(session_id, threading.Lock())
        if not lock.acquire(blocking=False):
            raise Busy(BUSY)
        try:
            yield
        finally:
            lock.release()

    def default_factory():
        try:
            model = UITModel(Settings.load())
        except ValueError as exc:
            raise ConfigError(str(exc)) from None
        return SpeakingService(model, store, clock=clock, trace_dir=trace_dir)

    make_service = service_factory or default_factory

    def view(session_id):
        return session_view(store.get(session_id), store.updated_at(session_id), clock())

    def shown(request, session_id):
        """Learner view: the band stays hidden while the score awaits teacher review."""
        return mask_session_view(view(session_id), find_record(request, "uc03", session_id))

    def record_session(request, principal, session_id):
        session = store.get(session_id)
        if session.part == "completed" and session.assessment:
            record_safely(request, trace_dir, session.run_ids[-1] if session.run_ids else None,
                          record_speaking_session, principal.user_id, session)

    def step(request, principal, session_id, run):
        """Run one agent step under the session lock; collects only this request's events."""
        events = []
        try:
            with claim(session_id):
                run(make_service(), events.append)
        except ConfigError as exc:
            return error(503, str(exc))
        except Busy:
            raise
        except Exception as exc:  # noqa: BLE001 - HTTP boundary: map every failure to JSON
            if any(e["event"] == "run_failed" for e in events):
                known = isinstance(exc, (ModelError, AgentError))
                detail = str(exc) if known else "Bước agent thất bại; bài đã lưu, hãy thử lại."
                return error(502, detail, session=shown(request, session_id))
            if isinstance(exc, ModelError | AgentError):
                return error(502, str(exc), session=shown(request, session_id))
            if isinstance(exc, ValueError):
                return error(400, str(exc))
            log.exception("unexpected failure in agent step")
            return error(500, "Lỗi nội bộ của máy chủ.")
        record_session(request, principal, session_id)
        return {"session": shown(request, session_id),
                "events": mask_trace_rows(events, find_record(request, "uc03", session_id))}

    @app.exception_handler(NotFound)
    def not_found(_, exc):
        return error(404, str(exc))

    @app.exception_handler(Ambiguous)
    @app.exception_handler(Busy)
    def conflict(_, exc):
        return error(409, str(exc))

    @app.exception_handler(RequestValidationError)
    def bad_request(_, exc):
        return error(400, "Dữ liệu gửi lên không hợp lệ.")

    @app.get("/api/health")
    def health():
        load_dotenv(ROOT / ".env")
        return {"ok": True, "descriptors_installed": DESCRIPTORS.exists(),
                "model_configured": bool(os.getenv("OPENAI_API_KEY")),
                "writing_index_installed": (writing_index_path or DEFAULT_WRITING_INDEX).exists()}

    @app.get("/api/bank")
    def bank():
        try:
            return [bank_view(item) for item in load_bank()]
        except ValueError as exc:
            return error(500, str(exc))

    def session_key(request, principal, key, *, full_only=False):
        """Resolve a (prefix of a) session id among the caller's own sessions. Someone else's
        session answers exactly like a missing one, and the attempt is audited."""
        mine = owned_ids(request, "speaking_session", principal)
        if mine is None:
            return resolve_session_id(store, key, full_only=full_only)
        scoped = SimpleNamespace(session_ids=lambda: [i for i in store.session_ids() if i in mine])
        try:
            return resolve_session_id(scoped, key, full_only=full_only)
        except NotFound:
            try:
                other = resolve_session_id(store, key, full_only=full_only)
            except LookupError:
                other = None
            if other:
                audit_denied(request, principal, "speaking_session", other)
            raise

    @app.get("/api/sessions")
    def list_sessions(request: Request, principal: Principal = Depends(learner_principal)):
        mine = owned_ids(request, "speaking_session", principal)
        return [session_summary(s, updated) for s, updated in store.list_sessions()
                if mine is None or s.session_id in mine]

    @app.post("/api/sessions", status_code=201)
    def create_session(body: CreateBody, request: Request,
                       principal: Principal = Depends(learner_principal)):
        try:
            service = make_service()
        except ConfigError as exc:
            return error(503, str(exc))
        if not (service.agent.knowledge_path or DESCRIPTORS).exists():
            return error(400, "Chưa cài Speaking descriptors. Chạy bước setup trong README trước.")
        try:
            session = service.start(body.item_id, body.mode)
        except ValueError as exc:
            return error(400, str(exc))
        register_owner(request, "speaking_session", session.session_id, principal)
        return view(session.session_id)

    @app.post("/api/sessions/import", status_code=201)
    def import_session(request: Request, principal: Principal = Depends(learner_principal)):
        try:
            session = load_upload(request)
        except (ValueError, KeyError, TypeError) as exc:
            return error(400, f"Tệp phiên không hợp lệ: {str(exc)[:300]}")
        if session.session_id in store.session_ids():
            return error(409, "Phiên này đã tồn tại; không ghi đè.")
        register_owner(request, "speaking_session", session.session_id, principal)
        store.save_attempt(session)
        return shown(request, session.session_id)

    @app.get("/api/sessions/{key}")
    def get_session(key: str, request: Request,
                    principal: Principal = Depends(learner_principal)):
        return shown(request, session_key(request, principal, key))

    @app.get("/api/sessions/{key}/lexis-candidates")
    def lexis_candidates(key: str, request: Request,
                         principal: Principal = Depends(learner_principal)):
        """UC-06 intake: Lexical Resource quotes of the learner's own finished session
        (response only, never traced). The learner confirms which word becomes a card."""
        session = store.get(session_key(request, principal, key))
        return {"session_id": session.session_id,
                "candidates": speaking_lexis_candidates(session.assessment, session.answers),
                "improvements": list((session.assessment or {}).get("improvements") or [])}

    @app.delete("/api/sessions/{key}", status_code=204)
    def delete_session(key: str, request: Request,
                       principal: Principal = Depends(learner_principal)):
        session_id = session_key(request, principal, key, full_only=True)
        with claim(session_id):
            store.delete(session_id)
        forget_owner(request, "speaking_session", session_id)
        with guard:
            locks.pop(session_id, None)

    @app.post("/api/sessions/{key}/answer")
    def answer(key: str, body: AnswerBody, request: Request,
               principal: Principal = Depends(learner_principal)):
        session_id = session_key(request, principal, key)
        return step(request, principal, session_id,
                    lambda svc, cb: svc.answer(session_id, body.text, cb))

    @app.post("/api/sessions/{key}/retry")
    def retry(key: str, request: Request, principal: Principal = Depends(learner_principal)):
        session_id = session_key(request, principal, key)
        return step(request, principal, session_id, lambda svc, cb: svc.retry(session_id, cb))

    @app.post("/api/sessions/{key}/begin-part2")
    def begin_part2(key: str, request: Request,
                    principal: Principal = Depends(learner_principal)):
        session_id = session_key(request, principal, key)
        try:
            with claim(session_id):
                make_service().begin_part2(session_id)
        except ConfigError as exc:
            return error(503, str(exc))
        except ValueError as exc:
            return error(400, str(exc))
        return shown(request, session_id)

    @app.get("/api/sessions/{key}/export")
    def export_session(key: str, request: Request,
                       principal: Principal = Depends(learner_principal)):
        session = store.get(session_key(request, principal, key))
        data = mask_session_view(session.model_dump(mode="json"),
                                 find_record(request, "uc03", session.session_id))
        return Response(
            json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json",
            headers={"Content-Disposition":
                     f'attachment; filename="{session_code(session.session_id).lower()}.json"'},
        )

    @app.get("/api/sessions/{key}/trace")
    def trace(key: str, request: Request, principal: Principal = Depends(learner_principal)):
        session = store.get(session_key(request, principal, key))
        return mask_trace_rows(read_trace(session, trace_dir),
                               find_record(request, "uc03", session.session_id))

    def default_srs_model():
        return UITModel(Settings.load())

    srs_store = srs_store or SrsStore()
    app.include_router(build_auth_router())
    app.include_router(build_speech_router(speech_transcriber_factory))
    app.include_router(build_dashboard_router(trace_dir))
    app.include_router(build_srs_router(
        srs_store, srs_model_factory or default_srs_model, clock, trace_dir))
    
    writing = {}  # built on first use: importing/creating the app opens no Writing database

    def once(key, make):
        if key not in writing:  # `setdefault(key, make())` would run make() (DDL, model load) every time
            writing[key] = make()
        return writing[key]

    def get_writing_store():
        return once("store", lambda: writing_store or WritingStore())

    def default_writing_service():
        try:
            model = BudgetedModel(UITModel(writing_settings(Settings.load())))
        except ValueError as exc:
            raise WritingConfigError(str(exc)) from None
        embedder = once("embedder", LocalEmbedder)  # keep the ONNX model loaded
        return WritingService(model, get_writing_store(), index_path=writing_index_path,
                              embedder=embedder, clock=clock, trace_dir=trace_dir)

    app.include_router(build_writing_router(
        get_writing_store, writing_service_factory or default_writing_service, trace_dir))

    # UC-07 panel. Integration hooks, read whenever a service is built:
    # app.state.panel_hooks = {"on_result": callable(PanelResult), "owner_hook": callable(run_id)}
    app.state.panel_hooks = make_panel_hooks(trace_dir)

    def get_panel_store():
        return once("panel_store", lambda: panel_store or PanelStore())

    # The teacher's submission view reads the same stores this app writes to.
    app.state.submission_sources = Sources(get_writing_store, get_panel_store, lambda: store,
                                           make_exam_store)

    def default_panel_service():
        try:
            factories = default_model_factories()
        except ValueError as exc:
            raise PanelConfigError(str(exc)) from None
        embedder = once("embedder", LocalEmbedder)
        hooks = app.state.panel_hooks
        return PanelService(factories, get_panel_store(), index_path=writing_index_path,
                            embedder=embedder, clock=clock, trace_dir=trace_dir,
                            on_result=hooks.get("on_result"), owner_hook=hooks.get("owner_hook"))

    app.include_router(build_panel_router(
        get_panel_store, panel_service_factory or default_panel_service, get_writing_store,
        trace_dir))

    # UC-10 weekly reports, teacher review, report assistant.
    def get_report_store():
        return once("report_store", lambda: report_store or ReportStore())

    def default_report_service():
        return once("report_service", lambda: ReportService(
            get_report_store(), app.state.progress, app.state.auth,
            model_factory=report_model_factory or default_srs_model, clock=clock,
            trace_dir=trace_dir))

    def report_cleanup(learner_id):
        if report_store is None and not (ROOT / "runtime" / "reports.sqlite3").exists():
            return 0  # nothing was ever stored: do not create a database just to delete from it
        return get_report_store().delete_learner(learner_id)

    app.state.report_cleanup = report_cleanup
    app.include_router(build_report_router(
        get_report_store, report_service_factory or default_report_service,
        report_model_factory or default_srs_model, clock, trace_dir))

    def default_placement_service():
        # One service (one SQLite checkpointer connection) for the app's lifetime, opened lazily.
        return once("placement", lambda: PlacementService(
            PlacementStore(), default_srs_model, clock=clock, trace_dir=trace_dir))

    from api.mock_routes import build_mock_router, mock_recovery
    mock_model = srs_model_factory or default_srs_model

    def default_mock_writing_model():
        # Same settings as UC-02: a Writing run needs the longer timeout and output budget.
        return BudgetedModel(UITModel(writing_settings(Settings.load())))

    # UC-09 Writing tasks use the UC-02 pipeline (shared index and loaded embedder).
    mock_writing = mock_writing_grader or MockWritingGrader(
        srs_model_factory or default_mock_writing_model, index_path=writing_index_path,
        embedder_factory=lambda: once("embedder", LocalEmbedder))
    exam_gradebook = exam_gradebook_for(app.state)
    app.include_router(build_mock_router(mock_model, make_exam_store, gradebook=exam_gradebook,
                                         writing=mock_writing))

    # The grading recovery loop must run under the app itself: a router-level lifespan is not
    # guaranteed to be honoured by include_router. No request or principal is involved.
    outer_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan_with_mock_recovery(application):
        async with outer_lifespan(application):
            async with mock_recovery(mock_model, make_exam_store, exam_gradebook,
                                     mock_recovery_interval, mock_writing):
                yield

    app.router.lifespan_context = lifespan_with_mock_recovery

    placement_factory = placement_service_factory or default_placement_service
    app.include_router(build_placement_router(placement_factory))
    app.include_router(build_me_router(
        speaking_store=store, writing_store_factory=get_writing_store, srs_store=srs_store,
        placement_service_factory=placement_factory, exam_store_factory=make_exam_store,
        trace_dir=trace_dir))

    if (WEB_DIST / "index.html").exists():
        # Mounted last so it never shadows the /api routes.
        app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
    return app
