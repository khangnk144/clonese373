"""The learner's own data: score records and "delete my data"."""

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from agent.progress.models import ESTIMATE_DISCLAIMER
from agent.progress.review_rules import band_label, band_source, visible_band
from api.auth import audit, auth_on, learner_principal

log = logging.getLogger("uvicorn.error")


class DeleteBody(BaseModel):
    confirm: bool = False


def record_view(record) -> dict:
    """What a learner may see of a score record: no band while pending or rejected."""
    band = visible_band(record)
    return {"record_id": record.record_id, "skill": record.skill, "uc": record.uc,
            "task": record.task, "created_at": record.created_at, "visible_band": band,
            "band_source": band_source(record), "label": band_label(record),
            "criteria": record.criteria if band is not None else None,
            "weaknesses": record.weaknesses if band is not None else [],
            "review_status": record.review_status, "teacher_note": record.teacher_note,
            "estimate_disclaimer": ESTIMATE_DISCLAIMER}


def build_router(*, speaking_store, writing_store_factory, srs_store, placement_service_factory,
                 exam_store_factory, trace_dir=None) -> APIRouter:
    """Every argument is a store or a lazy factory, so building the router opens nothing."""
    router = APIRouter(prefix="/api/me")

    @router.get("/records")
    def my_records(request: Request, principal=Depends(learner_principal)):
        records = request.app.state.progress.list_records(principal.user_id)
        audit(request, principal, "view_records", target_learner_id=principal.user_id,
              resource_kind="score_record", new_value={"count": len(records)})
        return {"estimate_disclaimer": ESTIMATE_DISCLAIMER,
                "records": [record_view(r) for r in records]}

    @router.delete("/data")
    def delete_my_data(body: DeleteBody, request: Request, principal=Depends(learner_principal)):
        if not body.confirm:
            return JSONResponse({"detail": "Cần xác nhận (confirm: true) để xóa dữ liệu của bạn."},
                                status_code=400)
        learner = principal.user_id
        state, warnings = request.app.state, []
        auth = state.auth if auth_on(request) else None

        def owned(kind):
            return auth.owned_ids(kind, learner) if auth else []

        def attempt(label, run):
            try:
                return run()
            except Exception:  # noqa: BLE001 - keep deleting the other stores
                log.exception("delete my data: %s failed", label)
                warnings.append(label)
                return 0

        deleted = {
            "progress": attempt("progress", lambda: state.progress.delete_learner(learner)),
            "reports": attempt("reports", lambda: getattr(
                state, "report_cleanup", lambda _learner: 0)(learner)),
            "srs_cards": attempt("srs_cards", lambda: srs_store.delete_learner(learner)),
            "writing_attempts": attempt("writing_attempts", lambda: _delete_ids(
                writing_store_factory, owned("writing_attempt"))),
            "speaking_sessions": attempt("speaking_sessions", lambda: speaking_store.delete_by_ids(
                owned("speaking_session"))),
            "mock_exams": attempt("mock_exams", lambda: exam_store_factory().delete_by_ids(
                owned("mock_exam"))),
            "placement_attempts": attempt("placement_attempts", lambda: _delete_placement(
                placement_service_factory, learner, owned("placement_attempt"))),
        }
        # Keep the owner rows when a store failed: its data must stay reachable for a retry.
        deleted["owner_rows"] = auth.delete_owners_of(learner) if auth and not warnings else 0
        if auth:
            deleted["audit_entries"] = state.audit.delete_learner_entries(learner)  # + tombstone
        result = {"deleted": deleted}
        if warnings:
            result["warnings"] = warnings
        return result

    return router


def _delete_ids(store_factory, ids) -> int:
    return store_factory().delete_by_ids(ids) if ids else 0


def _delete_placement(service_factory, learner, ids) -> int:
    if not ids:
        return 0
    service, count = service_factory(), 0
    for attempt_id in ids:
        try:
            service.delete(learner, attempt_id)
            count += 1
        except Exception:  # noqa: BLE001 - already gone is fine; the owner row is dropped anyway
            log.warning("placement attempt could not be deleted", exc_info=True)
    return count
