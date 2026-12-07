"""UC-09 HTTP layer: thin wrappers over agent/mock_exam.py (state) and agent/mock_grading.py
(grading). Contract: docs/uc09-mock-exam.md."""

from types import SimpleNamespace

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from agent.auth.models import Principal
from agent.mock_exam import Checkpoint, ExamStore, Mark, public_view  # noqa: F401 (re-exported)
from agent.mock_grading import EXAM_RUBRIC, grade_pending, recovery_loop  # noqa: F401
from agent.progress.view_masking import HIDDEN_RECORD, mask_trace_rows
from api.auth import audit, check_owner, forget_owner, learner_principal, register_owner
from api.lookup import read_trace


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


def build_mock_router(model_factory, exam_store_factory=ExamStore, gradebook=None, writing=None):
    """`gradebook` (agent.progress.hooks.ExamGradebook or None) records scores and masks scores
    still waiting for a teacher; without it nothing changes. `writing` is the Writing task grader
    (agent.mock_writing.MockWritingGrader). The background recovery loop is started by create_app
    (`mock_recovery`), not by this router."""
    router = APIRouter(prefix="/api/mock", dependencies=[Depends(learner_principal)])

    def on_scored(exam_id, skill, band, tasks=None):
        if gradebook:
            gradebook.record_section(exam_id, skill, band, tasks)

    def call(fn, *args):
        try:
            return fn(*args)
        except KeyError:
            raise HTTPException(404, "Không tìm thấy phiên.") from None
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    def mine(request, principal, key):
        """Someone else's exam answers exactly like a missing one (and is audited)."""
        if not check_owner(request, "mock_exam", key, principal):
            raise HTTPException(404, "Không tìm thấy phiên.")

    def shown(key, view):
        """Writing/Speaking scores awaiting a teacher show no number (and no overall)."""
        return gradebook.mask_view(key, view) if gradebook else view

    def record_submitted(store, key):
        """Reading/Listening are scored by code at submit: record them right away."""
        if not gradebook:
            return
        try:
            scores = store.update(key, lambda s: dict(s["scores"]))
        except Exception:  # noqa: BLE001 - the gradebook never fails the learner's request
            return
        for skill in ("reading", "listening"):
            if skill in scores:
                gradebook.record_section(key, skill, scores[skill])

    def schedule(background, store, key):
        background.add_task(grade_pending, store, key, model_factory, on_scored=on_scored,
                            writing=writing)

    @router.get("/papers")
    def catalog():
        """Which of the three papers can be started (the rest are still being authored)."""
        return exam_store_factory().catalog()

    @router.post("/papers/{number}")
    def start(number: int, request: Request, principal: Principal = Depends(learner_principal)):
        view = call(exam_store_factory().create, number)
        register_owner(request, "mock_exam", view["id"], principal)
        return view

    @router.get("/{key}")
    def resume(key: str, request: Request, principal: Principal = Depends(learner_principal)):
        mine(request, principal, key)
        return shown(key, call(exam_store_factory().update, key, public_view))

    @router.post("/{key}/reopen")
    def reopen(key: str, request: Request, principal: Principal = Depends(learner_principal)):
        mine(request, principal, key)
        return shown(key, call(exam_store_factory().reopen, key))

    @router.put("/{key}")
    def checkpoint(key: str, request: Checkpoint, background: BackgroundTasks,
                   http: Request, principal: Principal = Depends(learner_principal)):
        mine(http, principal, key)
        store = exam_store_factory()
        view = call(store.save, key, request)
        if request.confirm_submit:
            record_submitted(store, key)
        if request.confirm_submit and view["pending"]:
            schedule(background, store, key)
        return shown(key, view)

    @router.post("/{key}/retry")
    def retry(key: str, background: BackgroundTasks, request: Request,
              principal: Principal = Depends(learner_principal)):
        mine(request, principal, key)
        store = exam_store_factory()
        view = call(store.update, key, public_view)
        if view["pending"]:
            schedule(background, store, key)
        return shown(key, view)

    @router.post("/{key}/chat")
    def help_message(key: str, message: Message, request: Request,
                     principal: Principal = Depends(learner_principal)):
        mine(request, principal, key)
        return shown(key, call(exam_store_factory().chat, key, message.text))

    @router.get("/{key}/trace")
    def trace(key: str, request: Request, principal: Principal = Depends(learner_principal)):
        mine(request, principal, key)
        store = exam_store_factory()
        view = call(store.update, key, public_view)
        rows = read_trace(SimpleNamespace(run_ids=[view["run_id"]]), store.trace_dir)
        # Grading rows carry bands (grade_completed, compute_band): none while one is hidden.
        return mask_trace_rows(rows, HIDDEN_RECORD) if gradebook and gradebook.hidden_trace(
            key) else rows

    @router.delete("/{key}", status_code=204)
    def delete(key: str, request: Request, principal: Principal = Depends(learner_principal)):
        """Privacy delete: the exam (answers, essays) and its trace file."""
        mine(request, principal, key)
        if not exam_store_factory().delete_by_ids([key]):
            raise HTTPException(404, "Không tìm thấy phiên.")
        forget_owner(request, "mock_exam", key)
        audit(request, principal, "delete_data", target_learner_id=principal.user_id,
              resource_kind="mock_exam", resource_id=key)
        return Response(status_code=204)

    return router


def mock_recovery(model_factory, exam_store_factory=ExamStore, gradebook=None, interval=60.0,
                  writing=None):
    """Async context manager that runs the grading recovery loop (use it in the app lifespan)."""
    def on_scored(exam_id, skill, band, tasks=None):
        if gradebook:
            gradebook.record_section(exam_id, skill, band, tasks)

    return recovery_loop(exam_store_factory, model_factory, on_scored, interval, writing)
