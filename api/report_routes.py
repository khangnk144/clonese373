"""UC-10 HTTP layer: weekly reports, the teacher review queue, publish, audit and the assistant.

Thin: permissions live in agent/auth/policy.py, workflow rules in agent/reports/. Status codes:
- another class's learner, record or report -> 404, identical to a missing one, plus an
  `access_denied` audit row (the caller learns nothing about what exists);
- a role calling the other role's route -> 403 (+ `access_denied`);
- publishing while a score is pending, or before the report is ready -> 409.
Every view of a report, of score records or of a learner's submission is audited
(`view_report`, `view_records`, `view_attempt`)."""

import logging
import time
from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from agent.auth.policy import can_view_learner
from agent.config import ROOT
from agent.progress.models import ESTIMATE_DISCLAIMER
from agent.progress.store import RecordNotFound
from agent.reports import views
from agent.reports.assistant import ReportAssistant, bind_audit
from agent.reports.review import ReviewError, review_score
from agent.reports.service import PublishRefused, ReportBusy
from agent.reports.store import ReportNotFound
from agent.reports.submission import default_sources, load_submission
from agent.reports.tools import ToolBox
from agent.reports.weeks import parse_week, week_bounds
from agent.trace import Trace
from api.auth import audit, auth_on, current_principal, not_found

log = logging.getLogger("uvicorn.error")
NOT_FOUND = "Không tìm thấy."
NO_MODEL = "Chưa cấu hình model cho trợ lý báo cáo."


class ReviewBody(BaseModel):
    decision: str
    teacher_band: float | None = None
    note: str | None = None


class WeekBody(BaseModel):
    week: str | None = None


class QuestionBody(BaseModel):
    question: str


def _deny_role(request: Request, principal, role: str):
    audit(request, principal, "access_denied", resource_kind="route",
          resource_id=request.url.path, outcome="denied", reason="role_forbidden")
    who = "giáo viên" if role == "teacher" else "học viên"
    raise HTTPException(status_code=403, detail=f"Chức năng này chỉ dành cho {who}.")


def teacher_only(request: Request, principal=Depends(current_principal)):
    if principal.role != "teacher":
        _deny_role(request, principal, "teacher")
    return principal


def learner_only(request: Request, principal=Depends(current_principal)):
    if principal.role != "learner":
        _deny_role(request, principal, "learner")
    return principal


def _bad(detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=400)


def build_router(get_store, get_service, model_factory, clock=time.time, trace_dir=None
                 ) -> APIRouter:
    """`get_store()` -> ReportStore, `get_service()` -> ReportService (both lazy: building the
    router opens nothing); `model_factory()` -> model or raises ValueError when not configured."""
    router = APIRouter(prefix="/api")

    def deny_learner(request, principal, learner_id, kind, resource_id):
        """Audit and answer 404 for a learner/record outside the teacher's classes."""
        audit(request, principal, "access_denied", target_learner_id=learner_id,
              resource_kind=kind, resource_id=resource_id, outcome="denied",
              reason="other_class")
        return not_found(NOT_FOUND)

    def can_view(request, principal, learner_id) -> bool:
        if not auth_on(request):
            return principal.user_id == learner_id
        return can_view_learner(principal, learner_id, request.app.state.auth)

    def week_from(value) -> date:
        return parse_week(value, clock())

    # ---- teacher ---------------------------------------------------------------------
    @router.get("/teacher/classes")
    def teacher_classes(request: Request, principal=Depends(teacher_only)):
        state = request.app.state
        teacher = state.auth.get_user(principal.user_id)
        return {"estimate_disclaimer": ESTIMATE_DISCLAIMER,
                "classes": views.class_overview(state.auth, state.progress, get_store(), teacher)}

    @router.get("/teacher/reviews")
    def teacher_reviews(request: Request, principal=Depends(teacher_only)):
        state = request.app.state
        queue = views.review_queue(state.progress, state.auth, principal.user_id)
        counts: dict[str, int] = {}
        for item in queue:
            counts[item["learner_id"]] = counts.get(item["learner_id"], 0) + 1
        for learner_id, count in counts.items():
            audit(request, principal, "view_records", target_learner_id=learner_id,
                  resource_kind="review_queue", new_value={"pending": count})
        return {"estimate_disclaimer": ESTIMATE_DISCLAIMER, "count": len(queue),
                "reviews": queue}

    @router.get("/teacher/reviews/{record_id}/submission")
    def review_submission(record_id: str, request: Request, principal=Depends(teacher_only)):
        """The learner's own Writing essay / Speaking answers behind a score, read-only. Missing
        record and another class's record answer the same 404; every view is audited by ids."""
        state = request.app.state
        try:
            record = state.progress.get_record(record_id)
        except RecordNotFound:
            audit(request, principal, "access_denied", resource_kind="score_record",
                  resource_id=record_id, outcome="denied", reason="not_found")
            return not_found(NOT_FOUND)
        if not can_view(request, principal, record.learner_id):
            return deny_learner(request, principal, record.learner_id, "score_record", record_id)
        audit(request, principal, "view_attempt", target_learner_id=record.learner_id,
              resource_kind=record.uc, resource_id=record.attempt_ref)
        sources = getattr(state, "submission_sources", None) or default_sources()
        return load_submission(record, sources)

    @router.post("/teacher/reviews/{record_id}")
    def review(record_id: str, body: ReviewBody, request: Request,
               principal=Depends(teacher_only)):
        state = request.app.state
        try:
            outcome = review_score(
                state.progress, state.audit if auth_on(request) else None, state.auth,
                principal, record_id, decision=body.decision, teacher_band=body.teacher_band,
                note=body.note)
        except ReviewError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=exc.status)
        record, old, new = outcome.record, outcome.old, outcome.new
        result = {"record": views.teacher_record_view(record),
                  "old": old, "new": new, "reports_resumed": []}
        try:
            service = get_service()
            for report_id in service.resume_learner(record.learner_id):
                row = get_store().get(report_id)
                result["reports_resumed"].append(
                    {"report_id": report_id, "status": row["status"],
                     "status_label": views.STATUS_LABELS.get(row["status"])})
        except ReportBusy:
            result["warning"] = "Báo cáo đang được xử lý; sẽ tiếp tục sau."
        except Exception:  # noqa: BLE001 - the decision is saved; the workflow can be resumed
            log.exception("resuming reports after a review failed")
            result["warning"] = "Đã lưu quyết định nhưng chưa tiếp tục được báo cáo."
        return result

    @router.get("/teacher/learners/{learner_id}/reports")
    def learner_reports(learner_id: str, request: Request, week: str | None = Query(None),
                        principal=Depends(teacher_only)):
        state = request.app.state
        if not can_view(request, principal, learner_id):
            return deny_learner(request, principal, learner_id, "learner", learner_id)
        try:
            start = week_from(week)
        except ValueError as exc:
            return _bad(str(exc))
        store = get_store()
        row = store.find(learner_id, start.isoformat())
        lo, hi = week_bounds(start)
        records = [r for r in state.progress.list_records(learner_id, until=hi)
                   if lo <= r.created_at < hi]
        user = state.auth.get_user(learner_id)
        audit(request, principal, "view_records", target_learner_id=learner_id,
              resource_kind="week_records", resource_id=start.isoformat(),
              new_value={"count": len(records)})
        if row:
            audit(request, principal, "view_report", target_learner_id=learner_id,
                  resource_kind="report", resource_id=row["report_id"],
                  new_value={"status": row["status"]})
        return {
            "estimate_disclaimer": ESTIMATE_DISCLAIMER,
            "learner": {"learner_id": learner_id, "display_name": user.display_name,
                        "class_id": user.class_id},
            "week_start": start.isoformat(),
            "report": views.teacher_report_view(row) if row else None,
            "records": [views.teacher_record_view(
                r, learner_name=user.display_name,
                previous_band=views.previous_visible_band(state.progress, r)) for r in records],
            "reports": [views.report_summary(r) for r in store.list_for_learner(learner_id)]}

    @router.post("/teacher/learners/{learner_id}/reports")
    def start_report(learner_id: str, body: WeekBody, request: Request,
                     principal=Depends(teacher_only)):
        if not can_view(request, principal, learner_id):
            return deny_learner(request, principal, learner_id, "learner", learner_id)
        try:
            start = week_from(body.week)
        except ValueError as exc:
            return _bad(str(exc))
        if start > week_from(None):
            return _bad("Không tạo báo cáo cho tuần chưa tới.")
        try:
            created, row = get_service().start(learner_id, start, principal.user_id)
        except ReportBusy as exc:
            return JSONResponse({"detail": str(exc)}, status_code=409)
        audit(request, principal, "view_report", target_learner_id=learner_id,
              resource_kind="report", resource_id=row["report_id"],
              new_value={"status": row["status"], "created": created})
        return JSONResponse({"created": created, "report": views.teacher_report_view(row)},
                            status_code=201 if created else 200)

    @router.post("/teacher/reports/{report_id}/publish")
    def publish(report_id: str, request: Request, principal=Depends(teacher_only)):
        state = request.app.state
        try:
            row = get_store().get(report_id)
        except ReportNotFound:
            return not_found(NOT_FOUND)
        learner_id = row["learner_id"]
        if not can_view(request, principal, learner_id):
            return deny_learner(request, principal, learner_id, "report", report_id)
        if row["status"] == "published":
            return {"report": views.teacher_report_view(row), "already_published": True}

        def refuse(code: str, message: str, status: int = 409):
            audit(request, principal, "publish_report", target_learner_id=learner_id,
                  resource_kind="report", resource_id=report_id, outcome="denied", reason=code,
                  old_value={"status": row["status"]})
            return JSONResponse({"detail": message, "code": code}, status_code=status)

        start = date.fromisoformat(row["week_start"])
        lo, hi = week_bounds(start)
        pending = [r for r in state.progress.list_records(learner_id, until=hi)
                   if lo <= r.created_at < hi and r.review_status == "pending"]
        if pending or row["status"] == "awaiting_review":
            return refuse("pending_review", "Còn điểm đang chờ giáo viên duyệt; "
                          "chưa thể xuất bản báo cáo.")
        try:
            after = get_service().publish(report_id, principal.user_id)
        except PublishRefused as exc:
            return refuse(exc.code, str(exc))
        except ReportBusy as exc:
            return JSONResponse({"detail": str(exc)}, status_code=409)
        audit(request, principal, "publish_report", target_learner_id=learner_id,
              resource_kind="report", resource_id=report_id,
              old_value={"status": row["status"]}, new_value={"status": "published"})
        return {"report": views.teacher_report_view(after), "already_published": False}

    @router.get("/teacher/audit")
    def teacher_audit(request: Request, limit: int = Query(100, ge=1, le=500),
                      principal=Depends(teacher_only)):
        state = request.app.state
        return {"entries": views.teacher_audit(state.audit, state.auth, principal.user_id,
                                               limit)}

    # ---- assistant -------------------------------------------------------------------
    def run_assistant(request: Request, principal, question: str):
        state = request.app.state
        try:
            model = model_factory()
        except ValueError:  # not configured: over-permission questions are still refused
            model = None
        directory = (trace_dir or ROOT / "runtime" / "traces") / "reports"
        trace = Trace(directory, run_id=uuid4().hex)
        trace.emit("run_started", use_case="UC10_assistant", role=principal.role)
        box = ToolBox(principal, state.auth, state.progress, get_store(), clock=clock,
                      audit=bind_audit(state.audit if auth_on(request) else None, principal))
        answer = ReportAssistant(principal, state.auth, box, model, trace).ask(question)
        if answer.error == "no_model":
            return JSONResponse({"detail": NO_MODEL}, status_code=503)
        body = answer.model_dump()
        body["estimate_disclaimer"] = ESTIMATE_DISCLAIMER
        return JSONResponse(body, status_code=200)

    @router.post("/teacher/assistant")
    def teacher_assistant(body: QuestionBody, request: Request, principal=Depends(teacher_only)):
        return run_assistant(request, principal, body.question)

    @router.post("/me/assistant")
    def learner_assistant(body: QuestionBody, request: Request,
                          principal=Depends(learner_only)):
        return run_assistant(request, principal, body.question)

    # ---- learner ---------------------------------------------------------------------
    @router.get("/me/reports")
    def my_reports(request: Request, principal=Depends(learner_only)):
        rows = get_store().list_for_learner(principal.user_id, published_only=True)
        return {"estimate_disclaimer": ESTIMATE_DISCLAIMER,
                "reports": [views.report_summary(r) for r in rows]}

    @router.get("/me/reports/{report_id}")
    def my_report(report_id: str, request: Request, principal=Depends(learner_only)):
        try:
            row = get_store().get(report_id)
        except ReportNotFound:
            return not_found(NOT_FOUND)
        if row["learner_id"] != principal.user_id:
            audit(request, principal, "access_denied", target_learner_id=row["learner_id"],
                  resource_kind="report", resource_id=report_id, outcome="denied",
                  reason="not_own_data")
            return not_found(NOT_FOUND)
        if row["status"] != "published":  # drafts are never shown to the learner
            return not_found(NOT_FOUND)
        audit(request, principal, "view_report", target_learner_id=principal.user_id,
              resource_kind="report", resource_id=report_id)
        return views.learner_report_view(row)

    return router
