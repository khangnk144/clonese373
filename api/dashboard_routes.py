"""Operations dashboard: one read-only route, teachers only."""

from fastapi import APIRouter, Depends, Request

from agent.config import ROOT
from agent.observability import build_dashboard
from api.report_routes import teacher_only


def build_router(trace_dir=None) -> APIRouter:
    router = APIRouter()

    @router.get("/api/dashboard")
    def dashboard(request: Request, principal=Depends(teacher_only)):
        state = request.app.state
        return build_dashboard(trace_dir or ROOT / "runtime" / "traces",
                               state.audit, state.progress)

    return router
