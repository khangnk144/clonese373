"""JSON shapes the report routes return. Pure code over the stores, so it is unit-tested here.

Learner-facing shapes never carry an AI band that is not the visible band; the teacher-facing
review shapes do (the teacher must see the AI band to decide)."""

from agent.progress.models import ESTIMATE_DISCLAIMER
from agent.progress.review_rules import band_label, band_source, visible_band

REASON_LABELS = {
    "moderator_escalated": "Moderator chuyển lên giáo viên",
    "jump_vs_previous": "Điểm tăng/giảm đột biến so với lần trước",
    "integrity_flag": "Bài có cờ toàn vẹn (lạc đề, nghi sao chép hoặc chèn lệnh)",
    "low_confidence": "Độ tin cậy của AI thấp",
}
ACTION_LABELS = {
    "login": "Đăng nhập", "login_failed": "Đăng nhập sai", "logout": "Đăng xuất",
    "view_report": "Xem báo cáo", "view_attempt": "Xem bài làm", "view_records": "Xem điểm",
    "review_approve": "Duyệt điểm", "review_adjust": "Sửa điểm", "review_reject": "Từ chối điểm",
    "publish_report": "Xuất bản báo cáo", "delete_data": "Xoá dữ liệu",
    "access_denied": "Truy cập bị từ chối", "register": "Đăng ký",
}
STATUS_LABELS = {
    "processing": "Đang xử lý", "awaiting_review": "Chờ giáo viên duyệt điểm",
    "ready": "Sẵn sàng xuất bản", "published": "Đã xuất bản", "failed": "Lỗi",
    "empty_week": "Tuần chưa có dữ liệu",
}


def previous_visible_band(progress, record) -> float | None:
    """The learner's last visible band in the same skill before this record."""
    earlier = [r for r in progress.list_records(record.learner_id, skill=record.skill,
                                                until=record.created_at)
               if r.record_id != record.record_id and r.created_at <= record.created_at]
    for other in reversed(earlier):
        if visible_band(other) is not None:
            return visible_band(other)
    return None


def teacher_record_view(record, *, learner_name: str | None = None,
                        previous_band: float | None = None) -> dict:
    """Everything a teacher needs to review one score (attempt reference, no learner text)."""
    return {
        "record_id": record.record_id, "learner_id": record.learner_id,
        "learner_name": learner_name, "skill": record.skill, "uc": record.uc,
        "task": record.task, "attempt_ref": record.attempt_ref, "created_at": record.created_at,
        "ai_band": record.ai_band, "criteria": record.criteria, "flags": record.flags,
        "confidence": record.confidence, "review_status": record.review_status,
        "review_reason": record.review_reason,
        "reason_label": REASON_LABELS.get(record.review_reason or ""),
        "previous_visible_band": previous_band, "visible_band": visible_band(record),
        "band_source": band_source(record), "label": band_label(record),
        "teacher_band": record.teacher_band, "teacher_note": record.teacher_note,
        "reviewed_by": record.reviewed_by, "reviewed_at": record.reviewed_at,
        "estimate_disclaimer": ESTIMATE_DISCLAIMER}


def review_queue(progress, auth, teacher_id: str) -> list[dict]:
    learners = {u.user_id: u for u in auth.learners_of_teacher(teacher_id)}
    rows = []
    for record in progress.pending_for_learners(list(learners)):
        user = learners[record.learner_id]
        view = teacher_record_view(record, learner_name=user.display_name,
                                   previous_band=previous_visible_band(progress, record))
        view["class_id"] = user.class_id
        rows.append(view)
    return rows


def report_summary(row: dict) -> dict:
    payload = row.get("payload") or {}
    return {"report_id": row["report_id"], "learner_id": row["learner_id"],
            "class_id": row["class_id"], "week_start": row["week_start"],
            "week_end": payload.get("week_end"), "status": row["status"],
            "status_label": STATUS_LABELS.get(row["status"], row["status"]),
            "overall": payload.get("overall"), "pending_count": payload.get("pending_count"),
            "created_at": row["created_at"], "published_at": row["published_at"],
            "published_by": row["published_by"]}


def teacher_report_view(row: dict) -> dict:
    """Full stored report for a teacher, with workflow status and pending ids."""
    return {**report_summary(row), "report": row["payload"],
            "info": {k: v for k, v in (row.get("info") or {}).items()},
            "estimate_disclaimer": ESTIMATE_DISCLAIMER}


def learner_report_view(row: dict) -> dict:
    """What a learner receives: the stored report of a published row, nothing else."""
    return {**report_summary(row), "report": row["payload"],
            "estimate_disclaimer": ESTIMATE_DISCLAIMER}


def class_overview(auth, progress, reports, teacher) -> list[dict]:
    out = []
    for klass in auth.classes_of(teacher):
        learners = auth.learners_of_class(klass.class_id)
        ids = [u.user_id for u in learners]
        pending: dict[str, int] = {}
        for record in progress.pending_for_learners(ids):
            pending[record.learner_id] = pending.get(record.learner_id, 0) + 1
        latest = {}
        for row in reports.list_for_learners(ids):  # newest week first
            latest.setdefault(row["learner_id"], row)
        out.append({
            "class_id": klass.class_id, "name": klass.name,
            "pending_count": sum(pending.values()),
            "learners": [{
                "learner_id": u.user_id, "display_name": u.display_name,
                "pending_count": pending.get(u.user_id, 0),
                "latest_report": (None if u.user_id not in latest else {
                    "report_id": latest[u.user_id]["report_id"],
                    "week_start": latest[u.user_id]["week_start"],
                    "status": latest[u.user_id]["status"],
                    "status_label": STATUS_LABELS.get(latest[u.user_id]["status"])}),
            } for u in learners]})
    return out


def audit_view(entry, auth, viewer_learner_ids: set[str]) -> dict:
    """An audit row for a teacher. Names are resolved only for people in the teacher's scope;
    anyone else shows as an id."""
    def name(user_id):
        if not user_id:
            return None
        user = auth.get_user(user_id)
        if user and (user.role == "teacher" or user_id in viewer_learner_ids):
            return user.display_name
        return user_id
    return {"id": entry.id, "at": entry.at, "actor_id": entry.actor_id,
            "actor_name": name(entry.actor_id), "actor_role": entry.actor_role,
            "action": entry.action, "action_label": ACTION_LABELS.get(entry.action, entry.action),
            "target_learner_id": entry.target_learner_id,
            "target_name": name(entry.target_learner_id), "resource_kind": entry.resource_kind,
            "resource_id": entry.resource_id, "old_value": entry.old_value,
            "new_value": entry.new_value, "outcome": entry.outcome, "reason": entry.reason}


def teacher_audit(audit, auth, teacher_id: str, limit: int = 100) -> list[dict]:
    """Entries about the teacher's learners plus the teacher's own actions, newest first."""
    ids = {u.user_id for u in auth.learners_of_teacher(teacher_id)}
    entries = {e.id: e for e in audit.query(target_learner_ids=list(ids), limit=limit)}
    entries.update({e.id: e for e in audit.query(actor_id=teacher_id, limit=limit)})
    ordered = sorted(entries.values(), key=lambda e: e.id, reverse=True)[:limit]
    return [audit_view(e, auth, ids) for e in ordered]

