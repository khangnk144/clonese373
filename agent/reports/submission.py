"""The learner's own work behind a score record, for the teacher reviewing it (UC-10).

One loader per use case, each reading through the owning store's public API. The result is an
HTTP-response shape only: nothing here is traced or audited (the route audits ids, never text).
Seeded demo records have no stored attempt; their fictional work lives in data/demo/submissions.json."""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from agent.config import ROOT
from agent.writing.checks import count_words
from agent.writing.storage import AttemptNotFound

log = logging.getLogger(__name__)

DEMO_SUBMISSIONS = ROOT / "data" / "demo" / "submissions.json"
NOTE_GONE = "Bài làm gốc không còn được lưu (đã xoá hoặc hết hạn)."
NOTE_DEMO = "Điểm mẫu để demo, không có bài làm gốc."
NOTE_UNSUPPORTED = "Loại bài này chưa hỗ trợ xem bài làm gốc."
NOTE_ERROR = "Không đọc được bài làm gốc lúc này."


@dataclass
class Sources:
    """Lazy store getters, one per use case. Built lazily so importing opens no database."""

    writing: Callable
    panel: Callable
    speaking: Callable
    exam: Callable


@cache
def default_sources() -> Sources:
    """The stores at their default paths (what the running app uses unless wired otherwise)."""

    def lazy(make):
        cell = []

        def get():
            if not cell:
                cell.append(make())
            return cell[0]
        return get

    def writing():
        from agent.writing.storage import WritingStore
        return WritingStore()

    def panel():
        from agent.panel.storage import PanelStore
        return PanelStore()

    def speaking():
        from agent.storage import Store
        return Store()

    def exam():
        from agent.mock_exam import ExamStore
        return ExamStore()

    return Sources(lazy(writing), lazy(panel), lazy(speaking), lazy(exam))


class AttemptGone(Exception):
    """The stored attempt no longer exists (deleted, expired or never stored)."""


def _essay_part(title: str, prompt: str | None, essay: str | None) -> dict:
    text = (essay or "").strip() or None
    return {"title": title, "prompt": prompt, "kind": "essay", "text": text,
            "word_count": count_words(text) if text else 0, "turns": None}


def _turns_part(title: str, turns: list[dict]) -> dict:
    return {"title": title, "prompt": None, "kind": "turns", "text": None, "word_count": None,
            "turns": turns}


def _task_title(task: str | None) -> str:
    return {"task1": "Task 1", "task2": "Task 2"}.get(task or "", "Bài viết")


def _writing_attempt(record, sources: Sources) -> list[dict]:
    try:
        attempt = sources.writing().get(record.attempt_ref)
    except AttemptNotFound:
        raise AttemptGone from None
    return [_essay_part(_task_title(record.task), attempt.bank_item.get("prompt"),
                        attempt.essay)]


def _panel_run(record, sources: Sources) -> list[dict]:
    from agent.panel.storage import RunNotFound
    try:
        run = sources.panel().get(record.attempt_ref)
    except RunNotFound:
        raise AttemptGone from None
    return [_essay_part(_task_title(record.task), run.bank_item.get("prompt"), run.essay)]


def _speaking_session(record, sources: Sources) -> list[dict]:
    store = sources.speaking()
    if record.attempt_ref not in store.session_ids():
        raise AttemptGone
    session = store.get(record.attempt_ref)
    by_part: dict[int, list[dict]] = {}
    for answer in session.answers:
        by_part.setdefault(answer.part, []).append(
            {"part": answer.part, "question": answer.question, "answer": answer.text})
    return [_turns_part(f"Part {part}", turns) for part, turns in sorted(by_part.items())]


def _exam_state(record, sources: Sources) -> dict:
    """Questions and answers of the exam's section, read without writing to the exam."""
    skill = record.skill
    try:
        state = sources.exam().snapshot(record.attempt_ref)
    except KeyError:
        raise AttemptGone from None
    return {"questions": [dict(q) for q in state["paper"].get(skill, [])],
            "answers": dict(state["answers"].get(skill, {}))}


def _mock_exam(record, sources: Sources) -> list[dict]:
    if record.skill not in ("writing", "speaking"):
        raise AttemptGone
    state = _exam_state(record, sources)
    questions, answers = state["questions"], state["answers"]
    if record.skill == "writing":
        return [_essay_part(f"Task {i + 1}", q.get("question_text"), answers.get(str(i)))
                for i, q in enumerate(questions)]
    by_part: dict[int, list[dict]] = {}
    for i, q in enumerate(questions):
        text = (answers.get(str(i)) or "").strip()
        label = str(q.get("topic") or "")
        part = int(label[-1]) if label.startswith("Part ") and label[-1].isdigit() else None
        if text:
            by_part.setdefault(part or 0, []).append(
                {"part": part, "question": q.get("question_text", ""), "answer": text})
    return [_turns_part(f"Part {part}" if part else "Câu trả lời", turns)
            for part, turns in sorted(by_part.items())]


LOADERS = {"uc02": _writing_attempt, "uc07": _panel_run, "uc03": _speaking_session,
           "uc09": _mock_exam}


def _demo_parts(record_id: str, path: Path) -> list[dict] | None:
    """Fictional work for a seeded record, or None when the file has no entry for it."""
    try:
        entries = json.loads(path.read_text(encoding="utf8"))
    except FileNotFoundError:
        return None
    parts = (entries.get(record_id) or {}).get("parts")
    if not parts:
        return None
    return [_essay_part(p["title"], p.get("prompt"), p.get("text")) if p["kind"] == "essay"
            else _turns_part(p["title"], p["turns"]) for p in parts]


def load_submission(record, sources: Sources, demo_path: Path = DEMO_SUBMISSIONS) -> dict:
    """The response body for one score record (see the route). Never raises for a missing or
    unreadable attempt: `available` is false and `note` says why."""
    body = {"record_id": record.record_id, "uc": record.uc, "skill": record.skill,
            "task": record.task, "available": False, "note": None, "parts": []}
    try:
        if record.simulated:
            parts, missing = _demo_parts(record.record_id, demo_path), NOTE_DEMO
        elif record.uc in LOADERS:
            parts, missing = LOADERS[record.uc](record, sources), NOTE_GONE
        else:
            parts, missing = None, NOTE_UNSUPPORTED
    except AttemptGone:
        parts, missing = None, NOTE_GONE
    except Exception:  # noqa: BLE001 - a broken store must not fail the review screen
        log.exception("cannot load the submission behind a score record")
        parts, missing = None, NOTE_ERROR
    if parts:
        body.update(available=True, parts=parts)
    else:
        body["note"] = missing
    return body
