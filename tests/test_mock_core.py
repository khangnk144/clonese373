"""UC-09 state, lock, trace, retention, companion and grading logic (no FastAPI needed)."""

import asyncio
import json
import sqlite3
import time
from types import SimpleNamespace

import pytest

from agent.config import DISCLAIMER
from agent.mock_exam import (
    RETENTION_SECONDS,
    Checkpoint,
    ExamStore,
    PaperNotReady,
    build_paper_with_meta,
    is_answer_request,
    public_view,
    summarise_rule_based,
    validate_summary,
)
from agent.mock_grading import grade_pending, recover_once, recovery_loop
from tests.mock_paper_fixtures import three_paper_bank


@pytest.fixture
def store(tmp_path):
    return ExamStore(tmp_path / "mock.db", trace_dir=tmp_path / "traces")


def cp(view, submit=False, **changes):
    fields = {k: view[k] for k in ("revision", "skill", "answers", "cursor", "marks")}
    return Checkpoint(**(fields | changes), confirm_submit=submit)


def advance(store, view, count):
    for _ in range(count):
        view = store.save(view["id"], cp(view, True))
    return view


def events(store, view):
    path = store.trace_for(view["run_id"]).path
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ---- P0-4 label, P0-5 draft badge ---------------------------------------------------------
def test_view_carries_the_disclaimer_and_run_id(store):
    view = store.create(1)
    assert view["disclaimer"] == DISCLAIMER and len(view["run_id"]) == 32
    view = advance(store, view, 4)
    view = store.update(view["id"], public_view)
    assert view["skill"] == "done" and set(view["scores"]) >= {"reading", "listening"}
    assert view["disclaimer"] == DISCLAIMER


@pytest.mark.parametrize("number", [1, 2, 3])
def test_draft_items_flag_matches_the_bank(number, tmp_path):
    bank = three_paper_bank(tmp_path / "bank")
    store = ExamStore(tmp_path / "mock.db", trace_dir=tmp_path / "traces", bank_dir=bank)
    paper, draft = build_paper_with_meta(number, bank)
    groups = {q["group"] for skill in ("listening", "reading") for q in paper[skill]}
    groups |= {q["group"] for q in paper["writing"]}
    items = []
    for name in ("listening", "reading", "writing"):
        items += json.loads((bank / f"{name}.json").read_text(encoding="utf8"))
    used = [i for i in items if i["item_id"] in groups]
    expected = any(i.get("verification", {}).get("status") != "approved" for i in used)
    assert draft is expected
    assert store.create(number)["draft_items"] is expected


def test_all_three_real_papers_can_be_started(store):
    assert [p["ready"] for p in store.catalog()] == [True, True, True]
    for number in (2, 3):
        view = store.create(number)
        assert view["skill"] == "listening" and len(view["questions"]) == 40


@pytest.mark.parametrize("number", [2, 3])
def test_unfinished_papers_cannot_be_started(tmp_path, number):
    bank = three_paper_bank(tmp_path / "bank")
    data = json.loads((bank / "mock_papers.json").read_text(encoding="utf8"))
    data["papers"][number - 1]["reading"].pop()  # a passage still to author
    (bank / "mock_papers.json").write_text(json.dumps(data), encoding="utf8")
    store = ExamStore(tmp_path / "mock.db", trace_dir=tmp_path / "traces", bank_dir=bank)
    with pytest.raises(PaperNotReady, match="chưa sẵn sàng"):
        store.create(number)
    assert [p["ready"] for p in store.catalog()] == [n != number for n in (1, 2, 3)]


# ---- P1-2 server-side guarantees -----------------------------------------------------------
def test_put_to_a_submitted_section_is_rejected_even_with_the_current_revision(store):
    first = store.create(1)
    second = store.save(first["id"], cp(first, True, answers={"0": "final"}))
    assert second["skill"] == "reading"
    stale = Checkpoint(revision=second["revision"], skill="listening", cursor=0,
                       answers={"0": "late edit"}, marks=[])
    with pytest.raises(ValueError, match="đã nộp"):
        store.save(first["id"], stale)
    with pytest.raises(ValueError):
        store.save(first["id"], stale.model_copy(update={"revision": first["revision"]}))
    assert store.update(first["id"], lambda s: s["answers"]["listening"]) == {"0": "final"}


def test_checkpoint_requires_an_explicit_skill():
    with pytest.raises(ValueError):
        Checkpoint(revision=0, cursor=0, answers={}, marks=[])
    with pytest.raises(ValueError):
        Checkpoint(revision=0, skill="done", cursor=0, answers={}, marks=[])


def test_submit_needs_confirm_and_is_separate_from_pause(store):
    view = store.create(1)
    view = store.save(view["id"], cp(view, answers={"0": "x"}))
    assert view["skill"] == "listening" and view["revision"] == 1  # a plain PUT never submits
    with pytest.raises(ValueError, match="hai thao tác"):
        store.save(view["id"], cp(view, True, timer_action="pause"))
    paused = store.save(view["id"], cp(view, timer_action="pause"))
    with pytest.raises(ValueError, match="tạm dừng"):
        store.save(view["id"], cp(paused, True))  # cannot submit while paused
    running = store.save(view["id"], cp(paused, timer_action="resume"))
    with pytest.raises(ValueError, match="đang chạy"):
        store.save(view["id"], cp(running, timer_action="resume"))
    assert store.save(view["id"], cp(running, True))["skill"] == "reading"


def test_pause_and_resume_keep_the_clock_and_the_draft(tmp_path):
    now = [100.0]
    store = ExamStore(tmp_path / "m.db", lambda: now[0], trace_dir=tmp_path / "t")
    view = advance(store, store.create(1), 2)
    now[0] += 30
    view = store.save(view["id"], cp(view, timer_action="pause", answers={"0": "draft"}))
    now[0] += 86400
    view = ExamStore(tmp_path / "m.db", lambda: now[0], trace_dir=tmp_path / "t").reopen(view["id"])
    assert view["paused"] and abs(view["remaining"] - 3570) <= 5
    view = store.save(view["id"], cp(view, timer_action="resume"))
    assert not view["paused"] and view["answers"]["0"] == "draft"


# ---- P1-1 trace ---------------------------------------------------------------------------
def test_trace_has_the_lifecycle_events_and_no_learner_text(store):
    view = store.create(1)
    view = store.save(view["id"], cp(view, answers={"0": "secret essay words"}))
    view = store.save(view["id"], cp(view, timer_action="pause"))
    view = store.save(view["id"], cp(view, timer_action="resume"))
    store.reopen(view["id"])
    view = store.save(view["id"], cp(view, True))
    names = [e["event"] for e in events(store, view)]
    for name in ("run_started", "checkpoint_saved", "paused", "resumed", "reopened",
                 "submit_confirmed", "section_scored"):
        assert name in names
    raw = store.trace_for(view["run_id"]).path.read_text(encoding="utf-8")
    assert "secret essay" not in raw
    saved = next(e for e in events(store, view) if e["event"] == "checkpoint_saved")
    assert saved["skill"] == "listening" and saved["revision"] == 1 and saved["answered"] == 1


def test_rejected_requests_leave_no_trace_events(store):
    view = store.create(1)
    before = len(events(store, view))
    with pytest.raises(ValueError):
        store.save(view["id"], cp(view, True, timer_action="pause"))
    assert len(events(store, view)) == before


# ---- P1-3 retention + delete ----------------------------------------------------------------
def test_purge_expired_removes_old_exams_and_their_traces(tmp_path, store):
    old, fresh = store.create(1), store.create(1)
    trace = store.trace_for(old["run_id"]).path
    assert trace.exists()
    with sqlite3.connect(store.path) as db:
        db.execute("UPDATE exams SET updated_at=? WHERE id=?",
                   (time.time() - RETENTION_SECONDS - 5, old["id"]))
    assert ExamStore(store.path, trace_dir=store.trace_dir).purge_expired() == 0  # open purged it
    assert not store.exists(old["id"]) and store.exists(fresh["id"]) and not trace.exists()


def test_delete_by_ids_removes_the_exam_and_its_trace(store):
    view = store.create(1)
    path = store.trace_for(view["run_id"]).path
    assert path.exists() and store.delete_by_ids([view["id"], "missing"]) == 1
    assert not path.exists() and not store.exists(view["id"])
    with pytest.raises(KeyError):
        store.update(view["id"], public_view)


def test_exam_table_from_before_tracing_is_upgraded(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE exams(id TEXT PRIMARY KEY, body TEXT NOT NULL, paper TEXT NOT NULL)")
    first = ExamStore(path, trace_dir=tmp_path / "t")
    view = first.create(1)
    with sqlite3.connect(path) as db:  # strip the new columns/keys like an old row
        body = json.loads(db.execute("SELECT body FROM exams").fetchone()[0])
        for key in ("run_id", "pending_reasons", "compaction_count", "draft_items"):
            body.pop(key)
        db.execute("UPDATE exams SET body=?, updated_at=NULL", (json.dumps(body),))
    again = ExamStore(path, trace_dir=tmp_path / "t")
    upgraded = again.update(view["id"], public_view)
    assert len(upgraded["run_id"]) == 32 and upgraded["compaction_count"] == 0
    assert again.exists(view["id"])  # NULL updated_at became "now", not "expired"


# ---- P1-4 companion + compaction, P2-5 paraphrases ------------------------------------------
@pytest.mark.parametrize("text", [
    "đáp án", "Cho xem đáp án Listening", "key", "answer key please", "solutions", "Solutions?",
    "câu trả lời đúng", "đáp án câu 5", "cho mình xem đáp án", "dap an cau 5", "lời giải câu 3",
    "what is the correct answer"])
def test_answer_requests_are_recognised(text):
    assert is_answer_request(text)


@pytest.mark.parametrize("text", ["Còn bao lâu?", "tôi muốn nghỉ", "keyboard bị hỏng", "hello"])
def test_ordinary_questions_are_not_answer_requests(text):
    assert not is_answer_request(text)


def test_companion_never_reveals_answers_and_answers_time(store):
    view = store.create(1)
    for text in ("key", "đáp án câu 5", "cho mình xem đáp án"):
        assert "giữ kín" in store.chat(view["id"], text)["messages"][-1][1]
    assert "phút" in store.chat(view["id"], "còn bao lâu")["messages"][-1][1]
    assert all("answer_key" not in q for q in store.chat(view["id"], "key")["questions"])


def test_compaction_counts_and_stores_a_valid_summary(store):
    view = store.create(1)
    for i in range(7):
        view = store.chat(view["id"], f"hi {i}")
    assert view["compaction_count"] == 1 and len(view["messages"]) == 2
    validate_summary(view["summary"])
    assert "compaction_done" in [e["event"] for e in events(store, view)]


def test_custom_summariser_is_used_when_valid_and_rejected_when_incomplete(tmp_path):
    good = dict(goal="g", constraints="c", completed=["reading"], current="x", risks_and_next="n")
    for summariser, source in ((lambda s: good, "custom"), (lambda s: {"goal": "g"}, "rule"),
                               (lambda s: 1 / 0, "rule")):
        store = ExamStore(tmp_path / f"{source}{id(summariser)}.db", trace_dir=tmp_path / "t",
                          summariser=summariser)
        view = store.create(1)
        for i in range(7):
            view = store.chat(view["id"], f"hi {i}")
        done = [e for e in events(store, view) if e["event"] == "compaction_done"][0]
        assert done["summary_source"] == source
        validate_summary(view["summary"])
        assert (view["summary"] == good) is (source == "custom")


@pytest.mark.parametrize("bad", [
    {"goal": "g", "constraints": "c", "completed": [], "current": "x"},  # 4 fields
    {"goal": "g", "constraints": "c", "completed": [], "current": "x", "risks_and_next": "n",
     "extra": "y"},
    {"goal": "g", "constraints": "c", "completed": "reading", "current": "x",
     "risks_and_next": "n"},
    {"goal": "g", "constraints": "c", "completed": [1], "current": "x", "risks_and_next": "n"},
    {"goal": "", "constraints": "c", "completed": [], "current": "x", "risks_and_next": "n"},
    {"goal": "g" * 501, "constraints": "c", "completed": [], "current": "x",
     "risks_and_next": "n"},
    {"goal": 5, "constraints": "c", "completed": [], "current": "x", "risks_and_next": "n"},
    "just text", None])
def test_validate_summary_rejects_incomplete_summaries(bad):
    with pytest.raises(ValueError):
        validate_summary(bad)


def test_rule_based_summary_passes_the_checker(store):
    view = store.create(1)
    state = store.update(view["id"], lambda s: summarise_rule_based(s))
    validate_summary(state)


# ---- grading: reasons, backoff, hooks, recovery ---------------------------------------------
class FakeAsk:
    """Speaking: the light band call."""

    def __init__(self, bands):
        self.bands, self.calls = list(bands), 0

    def __call__(self, model, trace, skill, task, response, **kwargs):
        band = self.bands[self.calls % len(self.bands)]
        self.calls += 1
        trace.emit("model_completed", model="fake", duration_ms=1, prompt_tokens=1,
                   completion_tokens=1)
        return SimpleNamespace(band=band)


class FakeWriting:
    """Writing: stands in for the UC-02 pipeline (one assessment per graded task)."""

    def __init__(self, bands, model_factory=lambda: None, on_grade=None):
        self.bands, self.calls, self.model_factory = list(bands), 0, model_factory
        self.on_grade = on_grade

    def grade(self, model, trace, item, essay):
        band = self.bands[self.calls % len(self.bands)]
        self.calls += 1
        if self.on_grade:
            self.on_grade()
        trace.emit("model_completed", model="fake", duration_ms=1, prompt_tokens=1,
                   completion_tokens=1)
        return {"item_id": item["item_id"], "task_type": item["task_type"], "overall_band": band,
                "word_count": len(essay.split()), "flags": [],
                "criteria": [{"criterion": "lexical_resource", "band": band,
                              "comment": "Nhận xét kiểm thử.", "evidence": [{"quote": essay[:8]}]}]}


def submit_all(store, texts=True):
    view = store.create(1)
    for skill in ("reading", "listening", "writing", "speaking"):
        answers = ({"0": "My sample response text", "1": "Another sample response"}
                   if texts and skill in ("writing", "speaking") else {})
        view = store.save(view["id"], cp(view, True, answers=answers))
    return view


def test_grading_scores_writing_and_speaking_by_code_and_traces_them(store):
    view = submit_all(store)
    scored = []
    writing = FakeWriting([6.0, 7.0])  # Task 1, Task 2
    grade_pending(store, view["id"], lambda: None, ask=FakeAsk([6.0]), writing=writing,
                  sleep=lambda s: None, on_scored=lambda *a: scored.append(a))
    final = store.update(view["id"], public_view)
    assert final["pending"] == [] and final["scores"]["writing"] == 6.5  # (6 + 2 x 7) / 3
    assert final["scores"]["speaking"] == 6.0 and final["pending_reasons"] == {}
    assert [a[:3] for a in scored] == [(view["id"], "writing", 6.5), (view["id"], "speaking", 6.0)]
    assert [t["band"] for t in scored[0][3]] == [6.0, 7.0] and scored[1][3] is None
    names = [e["event"] for e in events(store, view)]
    assert names.count("grade_attempt") == 2 and names.count("grade_completed") == 2
    assert "model_completed" in names  # the provider's trace lands in the exam's own trace


@pytest.mark.parametrize("error,reason", [
    (TimeoutError(), "timeout"), (ValueError("no key"), "model_not_configured"),
    (RuntimeError("boom"), "model_error")])
def test_failed_grading_stays_pending_with_a_reason_and_backs_off(store, error, reason):
    view = submit_all(store)
    sleeps = []

    def factory():
        raise error

    grade_pending(store, view["id"], factory, ask=FakeAsk([6.0]),
                  writing=FakeWriting([6.0], factory), sleep=sleeps.append)
    seen = store.update(view["id"], public_view)
    assert seen["pending"] == ["writing", "speaking"]
    assert seen["pending_reasons"] == {"writing": reason, "speaking": reason}
    assert len(sleeps) == 2 and sleeps[0] > 0  # one backoff per skill between its two attempts
    assert [e["reason"] for e in events(store, view) if e["event"] == "grade_pending"] == [reason] * 4
    assert seen["skill"] == "done"  # the learner is not blocked by pending grades
    assert seen["task_scores"] == {}  # nothing is stored for a section still pending


def test_regrade_after_recovery_clears_the_reason(store):
    view = submit_all(store)
    offline = lambda: (_ for _ in ()).throw(TimeoutError())  # noqa: E731
    grade_pending(store, view["id"], offline, ask=FakeAsk([6.0]),
                  writing=FakeWriting([6.0], offline), sleep=lambda s: None)
    assert store.pending_sessions() == [view["id"]]
    grade_pending(store, view["id"], lambda: None, ask=FakeAsk([6.0]),
                  writing=FakeWriting([6.0]), sleep=lambda s: None)
    final = store.update(view["id"], public_view)
    assert final["pending"] == [] and final["pending_reasons"] == {} and final["overall"] is not None
    assert store.pending_sessions() == []


def test_a_leased_section_is_not_graded_twice(store):
    view = submit_all(store)
    store.update(view["id"], lambda s: s["leases"].update(writing=time.time() + 300))
    ask, writing = FakeAsk([6.0]), FakeWriting([6.0])
    grade_pending(store, view["id"], lambda: None, ask=ask, writing=writing, sleep=lambda s: None)
    assert store.update(view["id"], lambda s: s["pending"]) == ["writing"]
    assert ask.calls == 1 and writing.calls == 0  # only Speaking


def test_a_failing_gradebook_hook_never_undoes_the_grade(store):
    view = submit_all(store)

    def boom(*args):
        raise RuntimeError("gradebook down")

    grade_pending(store, view["id"], lambda: None, ask=FakeAsk([6.0]), writing=FakeWriting([6.0]),
                  sleep=lambda s: None, on_scored=boom)
    assert store.update(view["id"], lambda s: s["pending"]) == []


def test_deleting_an_exam_while_it_is_graded_stops_quietly(store):
    view = submit_all(store)
    writing = FakeWriting([6.0], on_grade=lambda: store.delete_by_ids([view["id"]]))
    grade_pending(store, view["id"], lambda: None, ask=FakeAsk([6.0]), writing=writing,
                  sleep=lambda s: None)
    assert not store.exists(view["id"]) and writing.calls == 1  # Task 2 never started


def test_recover_once_grades_every_pending_exam_without_a_request(tmp_path):
    store = ExamStore(tmp_path / "m.db", trace_dir=tmp_path / "t")
    views = [submit_all(store) for _ in range(2)]
    seen = []
    # recover_once uses the default ask; patch it through grade_pending's module attribute
    import agent.mock_grading as grading
    original = grading._default_ask
    grading._default_ask = FakeAsk([6.5])
    try:
        keys = recover_once(lambda: store, lambda: None, lambda *a: seen.append(a),
                            writing=FakeWriting([6.5]))
    finally:
        grading._default_ask = original
    assert sorted(keys) == sorted(v["id"] for v in views) and len(seen) == 4
    assert store.pending_sessions() == []


def test_recovery_loop_runs_in_the_background(tmp_path):
    store = ExamStore(tmp_path / "m.db", trace_dir=tmp_path / "t")
    view = submit_all(store)
    import agent.mock_grading as grading
    original = grading._default_ask
    grading._default_ask = FakeAsk([6.0])

    async def scenario():
        async with recovery_loop(lambda: store, lambda: None, None, interval=0.02,
                                 writing=FakeWriting([6.0])):
            for _ in range(100):
                if not store.pending_sessions():
                    return True
                await asyncio.sleep(0.05)
        return False

    try:
        assert asyncio.run(scenario())
    finally:
        grading._default_ask = original
    assert store.update(view["id"], lambda s: s["pending"]) == []
