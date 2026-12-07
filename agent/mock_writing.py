"""UC-09 Writing: grade each task with the UC-02 pipeline, without creating a UC-02 attempt.

Reused as they are: the deterministic checks (word count, plagiarism, relevance, injection),
WritingAgent (writing-assessment skill, descriptor retrieval, compute_band, evidence validator)
and build_assessment (off-topic caps, final schema). Nothing is written to the Writing store, so an
exam never shows up in the learner's UC-02 history; the gradebook keeps one uc09 record per
section. The UC-02 components trace metadata only, never essay text."""

import threading
from pathlib import Path
from types import SimpleNamespace

from agent.placement.scoring import round_half
from agent.writing.bank import load_writing_bank, writing_bank_version
from agent.writing.checks import count_words
from agent.writing.essay_input import validate_essay
from agent.writing.models import MIN_WORDS

EMPTY_CHARS = 3  # a shorter answer (or one without a word) scores 0 without a model call
TASK2_WEIGHT = 2
QUOTES_PER_CRITERION = 2


def section_band(task_bands) -> float:
    """Writing section band by code: (Task 1 + 2 x Task 2) / 3, rounded to the nearest 0.5."""
    return round_half((task_bands[0] + TASK2_WEIGHT * task_bands[1]) / (1 + TASK2_WEIGHT))


def writing_item(bank_dir, item_id) -> dict:
    """The bank item of an exam task. The paper was built from this bank, so drafts are allowed."""
    for item in load_writing_bank(Path(bank_dir) / "writing.json", allow_drafts=True):
        if item["item_id"] == item_id:
            return item
    raise LookupError("Đề Writing của bài thi không còn trong ngân hàng đề.")


def unscored_task(number: int, item_id: str, essay: str, invalid: bool = False) -> dict:
    """Band 0 by rule: an empty answer, or text the UC-02 input check refuses (`invalid`)."""
    return {"task": number, "item_id": item_id, "band": 0.0,
            "words": count_words(essay) if invalid else 0, "min_words": MIN_WORDS[f"task{number}"],
            "empty": not invalid, "invalid": invalid, "flags": [], "criteria": []}


def task_result(number: int, assessment: dict) -> dict:
    """What the exam keeps of a UC-02 assessment: bands, comments, two short quotes per criterion
    (the learner's own words), flags. Not the essay, corrections or retrieval details."""
    return {"task": number, "item_id": assessment["item_id"], "band": assessment["overall_band"],
            "words": assessment["word_count"], "min_words": MIN_WORDS[assessment["task_type"]],
            "empty": False, "invalid": False, "flags": list(assessment["flags"]),
            "criteria": [{"criterion": c["criterion"], "band": c["band"], "comment": c["comment"],
                          "quotes": [e["quote"] for e in c["evidence"][:QUOTES_PER_CRITERION]]}
                         for c in assessment["criteria"]]}


class MockWritingGrader:
    """`grade(model, trace, item, essay)` -> WritingAssessment dict. `model_factory` builds the
    Writing model (longer timeout and output budget than the light Speaking call). The index and
    embedder open on first use; `embedder_factory` lets the app share its loaded ONNX model and
    tests use the TEST_ONLY embedder."""

    def __init__(self, model_factory, *, index_path=None, corpus_path=None, embedder_factory=None):
        self.model_factory = model_factory
        self.index_path, self.corpus_path = index_path, corpus_path
        self.embedder_factory = embedder_factory
        self._parts = None
        self._lock = threading.Lock()

    def _components(self):
        with self._lock:  # the request's background task and the recovery loop may race here
            if self._parts is None:
                from agent.writing.embedder import LocalEmbedder
                from agent.writing.service import DEFAULT_INDEX
                from agent.writing.vector_store import VectorStore

                embedder = (self.embedder_factory or LocalEmbedder)()
                self._parts = VectorStore(self.index_path or DEFAULT_INDEX), embedder
            return self._parts

    def grade(self, model, trace, item: dict, essay: str) -> dict:
        # Imported lazily: LangGraph is not needed by the pure exam logic and its tests.
        from agent.writing.assemble import build_assessment
        from agent.writing.graph import WritingAgent
        from agent.writing.service import deterministic_checks

        index, embedder = self._components()
        attempt = SimpleNamespace(bank_item=item, essay=essay,
                                  bank_version=writing_bank_version(item))
        attempt.checks = deterministic_checks(item, essay, trace, self.corpus_path, embedder)
        info = index.ensure_compatible(embedder.name, embedder.dim)
        draft = WritingAgent(model, index, embedder).run(item, essay, attempt.checks, trace)
        return build_assessment(attempt, draft, info["version"], trace.run_id, trace, index,
                                embedder)


def grade_writing_tasks(questions, answers, *, grader, build_model, trace, bank_dir, done,
                        before_task):
    """Grade Task 1 then Task 2; returns (section band, task results). `done` keeps tasks graded
    by an earlier attempt of the same run (they are not graded again); `before_task()` renews
    the grading lease. The model is built only when a task needs it."""
    model = None
    for i, question in enumerate(questions):
        if i in done:
            continue
        number, item_id = i + 1, question["group"]
        raw = answers.get(str(i), "").strip()
        if len(raw) < EMPTY_CHARS or not count_words(raw):
            done[i] = unscored_task(number, item_id, raw)
            continue
        try:
            essay = validate_essay(raw)
        except ValueError:  # over-long or carries the reserved essay markers: never retried
            done[i] = unscored_task(number, item_id, raw, invalid=True)
            continue
        before_task()
        item = writing_item(bank_dir, item_id)
        model = model or build_model()
        done[i] = task_result(number, grader.grade(model, trace, item, essay))
        trace.emit("writing_task_graded", task=number, words=done[i]["words"],
                   flags=done[i]["flags"])
    tasks = [done[i] for i in range(len(questions))]
    return section_band([t["band"] for t in tasks]), tasks
