"""A teacher's decision on one pending score: permission, validation, write and audit in one
place, shared by the HTTP route and the evals. Raises ReviewError with the HTTP status."""

from dataclasses import dataclass

from agent.auth.models import Principal
from agent.auth.policy import PermissionDenied, require_teacher, require_view_learner
from agent.progress.store import RecordNotFound, ReviewConflict

MIN_NOTE = 3
DECISIONS = ("approve", "adjust", "reject")


class ReviewError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


@dataclass
class ReviewOutcome:
    record: object
    old: dict
    new: dict


def _audit(audit_log, principal: Principal, action: str, **fields) -> None:
    if audit_log is not None:
        audit_log.record(actor_id=principal.user_id, actor_role=principal.role, action=action,
                         **fields)


def review_score(progress, audit_log, auth, principal: Principal, record_id: str, *,
                 decision: str, teacher_band=None, note: str | None = None) -> ReviewOutcome:
    """Approve / adjust / reject a pending Writing or Speaking score of the teacher's learner.
    A record of another class answers 404 exactly like a missing one and is audited."""
    try:
        require_teacher(principal)
    except PermissionDenied:
        _audit(audit_log, principal, "access_denied", resource_kind="score_record",
               resource_id=record_id, outcome="denied", reason="role_forbidden")
        raise ReviewError(403, "Chức năng này chỉ dành cho giáo viên.") from None
    try:
        record = progress.get_record(record_id)
    except RecordNotFound:
        raise ReviewError(404, "Không tìm thấy.") from None
    try:
        require_view_learner(principal, record.learner_id, auth)
    except PermissionDenied as exc:
        _audit(audit_log, principal, "access_denied", target_learner_id=record.learner_id,
               resource_kind="score_record", resource_id=record_id, outcome="denied",
               reason=exc.code)
        raise ReviewError(404, "Không tìm thấy.") from None
    note = (note or "").strip()
    if decision not in DECISIONS:
        raise ReviewError(400, "decision phải là approve, adjust hoặc reject.")
    if decision == "adjust" and teacher_band is None:
        raise ReviewError(400, "Sửa điểm cần nhập band mới (bội số của 0.5 trong khoảng 0–9).")
    if decision != "approve" and len(note) < MIN_NOTE:
        raise ReviewError(400, "Sửa điểm hoặc từ chối cần ghi chú lý do.")
    try:
        old, new = progress.apply_review(record_id, decision=decision,
                                         reviewer_id=principal.user_id,
                                         teacher_band=teacher_band, note=note or None)
    except ReviewConflict as exc:
        raise ReviewError(409, str(exc)) from None
    except ValueError as exc:
        raise ReviewError(400, str(exc)) from None
    _audit(audit_log, principal, f"review_{decision}", target_learner_id=record.learner_id,
           resource_kind="score_record", resource_id=record_id, old_value=old, new_value=new,
           reason=record.review_reason)
    return ReviewOutcome(progress.get_record(record_id), old, new)
