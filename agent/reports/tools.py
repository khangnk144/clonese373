"""Tool layer of the report agent, bound to the caller's Principal.

Declared permissions (the "Agent báo cáo" row of the UC-10 table): it reads aggregated data of
the classes assigned to the caller and nothing else. It cannot write attempts or scores (it only
holds a read-only view of the gradebook) and cannot publish a report: `publish_report` and
`review` are not model tools, they exist only as authenticated teacher routes.

Every tool checks the Principal in code (`require_view_learner`, class membership). A denial is
audited as `access_denied`, then raised; the assistant shows it to the model as a refusal."""

from collections.abc import Callable
from datetime import date

from pydantic import BaseModel, ConfigDict

from agent.auth.models import Principal
from agent.auth.policy import PermissionDenied, require_view_learner
from agent.progress.models import ESTIMATE_DISCLAIMER
from agent.reports.collect import collect_week
from agent.reports.weeks import parse_week

TOOL_PERMISSIONS = {
    "teacher": ("list_my_classes", "list_class_learners", "get_learner_summary",
                "get_pending_reviews", "get_report"),
    "learner": ("list_my_classes", "get_learner_summary", "get_report"),
}
# What the report agent may do, as data (tests assert it against the real behaviour).
AGENT_POLICY = {
    "reads": "aggregated data of the caller's own scope (learner: self; teacher: own classes)",
    "can_write_attempts": False,
    "can_write_scores": False,
    "can_review": False,
    "can_publish": False,
}
MODEL_TOOLS = frozenset(name for names in TOOL_PERMISSIONS.values() for name in names)
DENIED_MESSAGES = {
    "not_own_data": "Bạn chỉ được xem dữ liệu của chính mình.",
    "other_class": "Bạn chỉ được xem học viên và lớp mình phụ trách.",
    "role_forbidden": "Vai trò của bạn không được dùng chức năng này.",
}
READ_ONLY_METHODS = ("list_records", "get_record", "get_weekly_targets", "activities",
                     "pending_for_learners")


class ReadOnlyProgress:
    """The gradebook as the report agent sees it: no method can write."""

    def __init__(self, progress):
        for name in READ_ONLY_METHODS:
            setattr(self, name, getattr(progress, name))


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArgs(_Args):
    pass


class ClassArgs(_Args):
    class_id: str


class LearnerWeekArgs(_Args):
    learner_id: str | None = None
    week: str | None = None


ARG_MODELS = {"list_my_classes": NoArgs, "list_class_learners": ClassArgs,
              "get_learner_summary": LearnerWeekArgs, "get_pending_reviews": NoArgs,
              "get_report": LearnerWeekArgs}


class ToolBox:
    def __init__(self, principal: Principal, auth, progress, reports, *, clock,
                 audit: Callable | None = None, catalog: dict | None = None):
        self.principal, self.auth, self.reports = principal, auth, reports
        self.progress = ReadOnlyProgress(progress)
        self.clock, self.catalog = clock, catalog
        self._audit = audit

    # ---- bookkeeping -----------------------------------------------------------------
    def audit(self, action, **fields):
        if self._audit:
            self._audit(action, **fields)

    def allowed_tools(self) -> tuple[str, ...]:
        return TOOL_PERMISSIONS.get(self.principal.role, ())

    def deny(self, code: str, *, target: str | None = None, kind="assistant_tool",
             resource=None) -> PermissionDenied:
        self.audit("access_denied", target_learner_id=target, resource_kind=kind,
                   resource_id=resource, outcome="denied", reason=code)
        return PermissionDenied(code, DENIED_MESSAGES.get(code, code))

    def call(self, name: str, arguments: dict | None = None) -> dict:
        if name not in self.allowed_tools():
            raise self.deny("role_forbidden", resource=name)
        args = ARG_MODELS[name].model_validate(arguments or {})  # ValidationError -> caller
        return getattr(self, name)(args)

    # ---- helpers -----------------------------------------------------------------------
    def _learner(self, learner_id: str | None) -> str:
        target = learner_id or self.principal.user_id
        try:
            require_view_learner(self.principal, target, self.auth)
        except PermissionDenied as exc:
            raise self.deny(exc.code, target=target, resource=target) from None
        return target

    def _week(self, value: str | None) -> date:
        return parse_week(value, self.clock())

    # ---- tools -------------------------------------------------------------------------
    def list_my_classes(self, _args=None) -> dict:
        user = self.auth.get_user(self.principal.user_id)
        classes = self.auth.classes_of(user) if user else []
        rows = []
        for klass in classes:
            row = {"class_id": klass.class_id, "name": klass.name}
            if self.principal.role == "teacher":
                row["learner_count"] = len(self.auth.learners_of_class(klass.class_id))
            rows.append(row)
        return {"classes": rows}

    def list_class_learners(self, args: ClassArgs) -> dict:
        if args.class_id not in self.principal.class_ids:
            raise self.deny("other_class", resource=args.class_id)
        learners = self.auth.learners_of_class(args.class_id)
        pending = {}
        for record in self.progress.pending_for_learners([u.user_id for u in learners]):
            pending[record.learner_id] = pending.get(record.learner_id, 0) + 1
        return {"class_id": args.class_id, "learners": [
            {"learner_id": u.user_id, "display_name": u.display_name,
             "pending_count": pending.get(u.user_id, 0)} for u in learners]}

    def get_learner_summary(self, args: LearnerWeekArgs) -> dict:
        learner = self._learner(args.learner_id)
        week = self._week(args.week)
        data = collect_week(self.progress, learner, week, catalog=self.catalog)
        body = data.model_dump(mode="json", exclude={"pending": True, "this_week": {
            "__all__": {"created_at", "uc", "teacher_note"}}})
        self.audit("view_records", target_learner_id=learner, resource_kind="week_summary",
                   resource_id=week.isoformat(), new_value={"records": len(data.this_week)})
        return {"estimate_disclaimer": ESTIMATE_DISCLAIMER, "summary": body}

    def get_pending_reviews(self, _args=None) -> dict:
        ids = [u.user_id for u in self.auth.learners_of_teacher(self.principal.user_id)]
        names = {u: (self.auth.get_user(u).display_name if self.auth.get_user(u) else u)
                 for u in ids}
        rows = [{"record_id": r.record_id, "learner_id": r.learner_id,
                 "learner_name": names[r.learner_id], "skill": r.skill,
                 "reason": r.review_reason}  # no band: the queue screen shows AI bands
                for r in self.progress.pending_for_learners(ids)]
        return {"pending": rows, "count": len(rows)}

    def get_report(self, args: LearnerWeekArgs) -> dict:
        learner = self._learner(args.learner_id)
        week = self._week(args.week)
        row = self.reports.find(learner, week.isoformat())
        learner_view = self.principal.role == "learner"
        if not row or (learner_view and row["status"] != "published"):
            return {"week_start": week.isoformat(), "status": "none",
                    "message": "Chưa có báo cáo đã xuất bản cho tuần này."}
        self.audit("view_report", target_learner_id=learner, resource_kind="report",
                   resource_id=row["report_id"], new_value={"status": row["status"]})
        payload = row["payload"] or {}
        return {"report_id": row["report_id"], "status": row["status"],
                "week_start": row["week_start"], "estimate_disclaimer": ESTIMATE_DISCLAIMER,
                "report": {k: payload.get(k) for k in (
                    "timeline", "this_week", "weaknesses", "plan_completion", "overall",
                    "suggestions", "pending_count", "message") if k in payload}}
