"""HTTP layer over SpeakingService. Contract: docs/web-api.md. No exam logic lives here."""

import logging
import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent.bank import load_bank
from agent.config import ROOT, Settings
from agent.graph import AgentError
from agent.panel.model_config import default_model_factories
from agent.panel.service import PanelService
from agent.panel.storage import PanelStore
from agent.placement.service import PlacementService
from agent.placement.storage import PlacementStore
from agent.provider import ModelError, UITModel
from agent.service import SpeakingService
from agent.srs.store import SrsStore
from agent.storage import Store
from agent.writing.embedder import LocalEmbedder
from agent.writing.model_settings import writing_settings
from agent.writing.service import DEFAULT_INDEX as DEFAULT_WRITING_INDEX
from agent.writing.service import WritingService
from agent.writing.storage import WritingStore
from agent.writing.token_budget import BudgetedModel
from api.lookup import Ambiguous, Busy, NotFound, read_trace, resolve_session_id
from api.panel_routes import ConfigError as PanelConfigError
from api.panel_routes import build_router as build_panel_router
from api.placement_routes import build_router as build_placement_router
from api.session_import import load_upload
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
               panel_service_factory=None, panel_store=None):
    """`service_factory`/`store`/`trace_dir`/`clock` let tests inject offline doubles; the
    store given here must be the one the factory's service writes to."""
    store = store or Store()
    clock = clock or time.time
    app = FastAPI(title="IELTS Speaking practice API")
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

    def step(session_id, run):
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
                return error(502, detail, session=view(session_id))
            if isinstance(exc, ModelError | AgentError):
                return error(502, str(exc), session=view(session_id))
            if isinstance(exc, ValueError):
                return error(400, str(exc))
            log.exception("unexpected failure in agent step")
            return error(500, "Lỗi nội bộ của máy chủ.")
        return {"session": view(session_id), "events": events}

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

    @app.get("/api/sessions")
    def list_sessions():
        return [session_summary(s, updated) for s, updated in store.list_sessions()]

    @app.post("/api/sessions", status_code=201)
    def create_session(body: CreateBody):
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
        return view(session.session_id)

    @app.post("/api/sessions/import", status_code=201)
    def import_session(request: Request):
        try:
            session = load_upload(request)
        except (ValueError, KeyError, TypeError) as exc:
            return error(400, f"Tệp phiên không hợp lệ: {str(exc)[:300]}")
        if session.session_id in store.session_ids():
            return error(409, "Phiên này đã tồn tại; không ghi đè.")
        store.save_attempt(session)
        return view(session.session_id)

    @app.get("/api/sessions/{key}")
    def get_session(key: str):
        return view(resolve_session_id(store, key))

    @app.delete("/api/sessions/{key}", status_code=204)
    def delete_session(key: str):
        session_id = resolve_session_id(store, key, full_only=True)
        with claim(session_id):
            store.delete(session_id)
        with guard:
            locks.pop(session_id, None)

    @app.post("/api/sessions/{key}/answer")
    def answer(key: str, body: AnswerBody):
        session_id = resolve_session_id(store, key)
        return step(session_id, lambda svc, cb: svc.answer(session_id, body.text, cb))

    @app.post("/api/sessions/{key}/retry")
    def retry(key: str):
        session_id = resolve_session_id(store, key)
        return step(session_id, lambda svc, cb: svc.retry(session_id, cb))

    @app.post("/api/sessions/{key}/begin-part2")
    def begin_part2(key: str):
        session_id = resolve_session_id(store, key)
        try:
            with claim(session_id):
                make_service().begin_part2(session_id)
        except ConfigError as exc:
            return error(503, str(exc))
        except ValueError as exc:
            return error(400, str(exc))
        return view(session_id)

    @app.get("/api/sessions/{key}/export")
    def export_session(key: str):
        session = store.get(resolve_session_id(store, key))
        return Response(
            session.model_dump_json(indent=2), media_type="application/json",
            headers={"Content-Disposition":
                     f'attachment; filename="{session_code(session.session_id).lower()}.json"'},
        )

    @app.get("/api/sessions/{key}/trace")
    def trace(key: str):
        return read_trace(store.get(resolve_session_id(store, key)), trace_dir)
    
    def default_srs_model():
        return UITModel(Settings.load())

    app.include_router(build_srs_router(
        srs_store or SrsStore(), srs_model_factory or default_srs_model, clock, trace_dir))
    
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
    app.state.panel_hooks = {}

    def get_panel_store():
        return once("panel_store", lambda: panel_store or PanelStore())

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

    def default_placement_service():
        # One service (one SQLite checkpointer connection) for the app's lifetime, opened lazily.
        return once("placement", lambda: PlacementService(
            PlacementStore(), default_srs_model, clock=clock, trace_dir=trace_dir))

    from api.mock_routes import build_mock_router
    app.include_router(build_mock_router(default_srs_model))

    app.include_router(build_placement_router(
        placement_service_factory or default_placement_service))

    if (WEB_DIST / "index.html").exists():
        # Mounted last so it never shadows the /api routes.
        app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
    return app
