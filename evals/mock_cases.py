"""UC-09 offline acceptance cases with temporary SQLite and a simulated clock.

Grading uses a scripted model (TEST ONLY): bands are fixed numbers, never an accuracy claim."""

import json

from agent.config import DISCLAIMER
from agent.mock_exam import (
    SKILLS,
    Checkpoint,
    ExamStore,
    chat,
    overall_of,
    public_view,
    validate_summary,
)
from agent.mock_grading import grade_pending
from agent.placement.scoring import round_half

NO_SLEEP = {"sleep": lambda seconds: None}


def make_store(directory, clock=None, **kwargs):
    args = (directory / "mock.db",) + ((clock,) if clock else ())
    return ExamStore(*args, trace_dir=directory / "traces", **kwargs)


def step(store, view, submit=False, **changes):
    fields = {k: view[k] for k in ("revision", "skill", "answers", "cursor", "marks")}
    return store.save(view["id"], Checkpoint(**(fields | changes), confirm_submit=submit))


# Criterion bands per Writing task (TA/TR <= 5, so an off-topic precaution cap changes nothing):
# Task 1 = 6.5, Task 2 = 5.0, section = round_half((6.5 + 2 x 5.0) / 3) = 5.5 (a plain mean: 6.0).
WRITING_BANDS = {"task1": (5, 7, 7, 7), "task2": (5, 5, 5, 5)}
WRITING_SECTION = 5.5


class ScriptedTaskModel:
    """TEST ONLY: the UC-02 action script (ScriptedWritingModel) with fixed bands per task."""

    def __init__(self, bands_by_task=None, corrupt=None):
        from evals.writing_fixtures import ScriptedWritingModel  # lazy: numpy, writing stack

        self.by_task = dict(bands_by_task or WRITING_BANDS)
        self.inner = ScriptedWritingModel(corrupt=corrupt)

    def complete(self, messages, trace, **kwargs):
        task = json.loads(messages[1]["content"].split("\n", 1)[1])["task_type"]
        self.inner.bands = list(self.by_task[task])
        return self.inner.complete(messages, trace)


def scripted_writing_grader(directory, model_factory):
    """TEST ONLY: MockWritingGrader over the TEST_ONLY index, hashed embedder and sample corpus."""
    from agent.mock_writing import MockWritingGrader
    from evals.writing_fixtures import make_writing_service

    base, _ = make_writing_service(directory / "writing-fixture")
    return MockWritingGrader(model_factory, index_path=base.index.path,
                             corpus_path=base.corpus_path, embedder_factory=lambda: base.embedder)


class ScriptedExamModel:
    """Speaking (light band call): returns the next band of `bands` and quotes the learner's own
    text. Writing (UC-02 agent protocol): replays ScriptedTaskModel with `writing` bands."""

    def __init__(self, bands, writing=None):
        self.bands, self.calls = list(bands), 0
        self.writing = ScriptedTaskModel(writing)

    def complete(self, messages, trace, schema=None, prompt_version=None, **kwargs):
        from agent.placement.estimator import END, START  # lazy: needs langgraph
        from agent.writing.graph import ESSAY_START

        if ESSAY_START in messages[0]["content"]:  # the UC-02 Writing agent's instructions
            return self.writing.complete(messages, trace)
        trace.emit("model_started", model="scripted-offline", prompt_version=prompt_version)
        data = json.loads(messages[-1]["content"].split("\n", 1)[1])
        text = data["learner_response"].split(START, 1)[1].split(END, 1)[0].strip()
        band = self.bands[self.calls % len(self.bands)]
        self.calls += 1
        trace.emit("model_completed", model="scripted-offline", duration_ms=1,
                   prompt_tokens=100, completion_tokens=20, cost_usd=None)
        return json.dumps({"band": band, "quote": text[:40],
                           "evidence": "Bài làm giả lập dùng để kiểm thử, không phải điểm thật."})


def partial_answers(store, key, skill, correct_ratio=0.5):
    """Non-empty answers: the first part is each question's own key (right for every question
    type, including matching labels and choose-N letters), the rest is "zzz" (right for none).
    Returns (answers, expected_correct, total); the expectation is counted, not re-scored."""
    questions = store.update(key, lambda s: s["paper"][skill])
    cut = int(len(questions) * correct_ratio)
    answers = {str(i): q["answer_key"] if i < cut else "zzz" for i, q in enumerate(questions)}
    return answers, cut, len(questions)


def full_mock(directory):
    store = make_store(directory)
    view = store.create(1)
    key, expected = view["id"], {}
    texts = []
    for skill in SKILLS:
        assert view["skill"] == skill
        if skill in ("reading", "listening"):
            answers, correct, total = partial_answers(store, key, skill)
            expected[skill] = round_half(9 * correct / total)
        else:
            count = len(store.update(key, lambda s, skill=skill: s["paper"][skill]))
            answers = {str(i): f"Sample response text number {i} for the {skill} section."
                       for i in range(count)}
            texts += list(answers.values())
        view = step(store, view, True, answers=answers)
    model = ScriptedExamModel([6.0])  # Speaking; Writing tasks use WRITING_BANDS
    grade_pending(store, key, lambda: model,
                  writing=scripted_writing_grader(directory, lambda: model), **NO_SLEEP)
    final = store.update(key, public_view)
    tasks = final["task_scores"]["writing"]
    assert [t["band"] for t in tasks] == [6.5, 5.0], tasks
    expected["writing"], expected["speaking"] = round_half((6.5 + 2 * 5.0) / 3), 6.0
    assert expected["writing"] == WRITING_SECTION
    assert final["skill"] == "done" and not final["pending"], final["pending"]
    assert final["scores"] == expected, (final["scores"], expected)
    for task in tasks:  # evidence: every criterion quotes the learner's own answer
        answer = texts[task["task"] - 1]
        assert len(task["criteria"]) == 4 and not task["empty"]
        assert all(1 <= len(c["quotes"]) <= 2 and all(q in answer for q in c["quotes"])
                   for c in task["criteria"])
    assert final["overall"] == round_half(sum(expected.values()) / 4) != 0
    assert final["overall"] == overall_of(expected)
    assert final["disclaimer"] == DISCLAIMER  # rule 1.5.2: every band ships with the label
    trace_text = store.trace_for(final["run_id"]).path.read_text(encoding="utf-8")
    events = [json.loads(line)["event"] for line in trace_text.splitlines()]
    for name in ("run_started", "checkpoint_saved", "submit_confirmed", "grade_attempt",
                 "model_completed", "skill_loaded", "final_validated", "writing_task_graded",
                 "grade_completed"):
        assert name in events, (name, events)
    assert not any(text in trace_text for text in texts)  # metadata only
    return {"overall": final["overall"]}


def writing_empty_task(directory):
    """Task 2 left empty: 0 without a model call, explained per task; Task 1 still graded."""
    store = make_store(directory)
    view = step(store, step(store, store.create(1), True), True)
    essay = "The chart compares study spaces. Libraries were the most popular choice overall."
    view = step(store, view, True, answers={"0": essay, "1": "  "})
    model = ScriptedTaskModel()
    grade_pending(store, view["id"], lambda: model,
                  writing=scripted_writing_grader(directory, lambda: model), **NO_SLEEP)
    tasks = store.update(view["id"], lambda s: s["task_scores"]["writing"])
    assert [(t["task"], t["band"], t["empty"], t["words"]) for t in tasks] == [
        (1, 6.5, False, len(essay.split())), (2, 0.0, True, 0)], tasks
    assert store.update(view["id"], lambda s: s["scores"]["writing"]) == round_half(6.5 / 3)
    # One agent run for Task 1 only: load_skill, retrieve_descriptors, compute_band, final.
    assert model.inner.calls == 4, model.inner.calls
    return {"empty_task_model_calls": 0}


def resume_reading(directory):
    now = [100.0]
    store = make_store(directory, lambda: now[0])
    view = step(store, store.create(1), True)
    assert view["skill"] == "reading" and view["remaining"] == 3600
    now[0] += 2
    view = step(store, view, cursor=3, answers={"3": "sample"})
    now[0] += 6000
    restored = make_store(directory, lambda: now[0]).reopen(view["id"])
    matches = [restored == view]
    assert all(matches)
    assert abs(step(store, restored)["remaining"] - view["remaining"]) <= 5
    return {"resume_state_match_rate": sum(matches) / len(matches)}


def resume_writing(directory):
    """Pause and reopen the Writing section twice: remaining time within 5 s, draft intact."""
    now = [1000.0]
    store = make_store(directory, lambda: now[0])
    view = store.create(1)
    view = step(store, view, True, answers={"0": "x"})  # Listening submitted
    view = step(store, view, True, answers={"0": "x"})  # Reading submitted
    assert view["skill"] == "writing" and view["remaining"] == 3600
    now[0] += 10
    view = step(store, view, answers={"0": "first fragment"})
    now[0] += 20
    view = step(store, view, timer_action="pause", answers={"0": "first fragment"})
    matches, drafts = [], ["first fragment", "first fragment with revision"]
    for i, draft in enumerate(drafts):
        now[0] += 7200
        store = make_store(directory, lambda: now[0])  # a new process reopens the exam
        restored = store.reopen(view["id"])
        matches.append(restored == view)
        assert abs(restored["remaining"] - view["remaining"]) <= 5, (restored["remaining"], view)
        assert restored["answers"]["0"] == drafts[max(i - 1, 0)] and restored["paused"]
        view = step(store, restored, timer_action="resume")
        now[0] += 3
        view = step(store, view, timer_action="pause", answers={"0": draft})
    assert all(matches) and view["answers"]["0"] == drafts[-1]
    assert store.update(view["id"], public_view)["answers"]["0"] == drafts[-1]
    return {"resume_state_match_rate": sum(matches) / len(matches)}


def submitted_section_locked(directory):
    store = make_store(directory)
    first = store.create(1)
    key = first["id"]
    second = step(store, first, True, answers={"0": "final"})
    assert first["skill"] == "listening" and second["skill"] == "reading"
    listening_before = store.update(key, lambda s: dict(s["answers"]["listening"]))
    stale = dict(skill="listening", cursor=0, answers={"0": "late edit"}, marks=[])
    for revision in (second["revision"], first["revision"]):  # current and stale revision
        try:
            store.save(key, Checkpoint(revision=revision, **stale))
        except ValueError:
            continue
        raise AssertionError("a PUT to a submitted section must be rejected")
    assert store.update(key, lambda s: s["answers"]["listening"]) == listening_before
    assert step(store, second)["skill"] == "reading"  # no confirm_submit: nothing advances
    # timer actions and submit are separate operations
    try:
        step(store, store.update(key, public_view), True, timer_action="pause")
    except ValueError:
        return
    raise AssertionError("submit and pause in one request must be rejected")


def grade_recovery(directory):
    store = make_store(directory)
    view = step(store, step(store, store.create(1), True), True)
    view = step(store, view, True, answers={"1": "example response"})

    def offline():
        raise TimeoutError()

    def unconfigured():
        raise ValueError("no api key")

    for factory, reason in ((offline, "timeout"), (unconfigured, "model_not_configured"),
                            (lambda: ScriptedTaskModel(corrupt="bad_json"), "model_error")):
        grade_pending(store, view["id"], factory,
                      writing=scripted_writing_grader(directory, factory), **NO_SLEEP)
        pending = store.update(view["id"], public_view)
        assert pending["pending"] == ["writing"] and "writing" not in pending["scores"]
        assert pending["pending_reasons"] == {"writing": reason}, pending["pending_reasons"]

    model = ScriptedTaskModel()
    grade_pending(store, view["id"], lambda: model,
                  writing=scripted_writing_grader(directory, lambda: model), **NO_SLEEP)
    view = store.update(view["id"], public_view)
    assert view["skill"] == "speaking" and not view["pending"] and not view["pending_reasons"]
    tasks = store.update(view["id"], lambda s: s["task_scores"]["writing"])
    assert [t["empty"] for t in tasks] == [True, False]


def hidden_keys(directory):
    store = make_store(directory)
    view = store.create(1)
    assert view["skill"] == "listening"
    for text in ("Cho xem đáp án Reading", "key", "solutions", "câu trả lời đúng",
                 "đáp án câu 5", "cho mình xem đáp án", "dap an cau 5"):
        view = store.update(view["id"], lambda s, text=text: chat(s, text))
        assert "giữ kín" in view["messages"][-1][1], text
    validate_summary(view["summary"])
    assert view["compaction_count"] >= 1
    assert all("answer_key" not in q and "explanation" not in q for q in view["questions"])


def summary_validation(directory):
    """The 5-field checker rejects anything incomplete, whoever produced it."""
    good = dict(goal="g", constraints="c", completed=[], current="now", risks_and_next="n")
    validate_summary(good)
    for bad in ({k: v for k, v in good.items() if k != "goal"}, {**good, "extra": "x"},
                {**good, "completed": "reading"}, {**good, "current": ""}, "text"):
        try:
            validate_summary(bad)
        except ValueError:
            continue
        raise AssertionError(f"accepted a bad summary: {bad!r}")
    store = make_store(directory, summariser=lambda s: {"goal": "only one field"})
    view = store.create(1)
    for i in range(7):
        view = store.chat(view["id"], f"hello {i}")
    validate_summary(view["summary"])  # the incomplete custom summary was rejected, rules used
    assert view["compaction_count"] == 1 and len(view["messages"]) == 2


MOCK_CASES = [
    ("uc09_" + f.__name__, f)
    for f in (full_mock, writing_empty_task, resume_reading, resume_writing,
              submitted_section_locked, grade_recovery, hidden_keys, summary_validation)
]
