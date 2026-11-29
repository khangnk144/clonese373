"""Durable four-skill practice exams. Only public_view crosses the learner boundary."""

import json
import logging
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import closing
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from agent.bank import drafts_enabled
from agent.config import DISCLAIMER, ROOT
from agent.placement.scoring import round_half, score_item
from agent.trace import Trace

log = logging.getLogger(__name__)

LEGACY_ORDER = ("listening", "reading", "writing", "speaking")
SKILLS = ("reading", "listening", "writing", "speaking")
MINUTES = {"reading": 60, "listening": 40, "writing": 60, "speaking": 15}
# Assignment 2.1: each Reading passage has 8-13 questions, so a paper of three passages has 24-39
# questions; the band is 9 * correct / actual question count (linear, see submit).
READING_QUESTIONS_MIN, READING_QUESTIONS_MAX = 8, 13
SUMMARY_FIELDS = {"goal", "constraints", "completed", "current", "risks_and_next"}
SUMMARY_TEXT_MAX = 500
# Same demo retention as Writing/Placement storage: an exam untouched for 7 days is purged.
RETENTION_SECONDS = 7 * 86400
HEX32 = re.compile(r"[0-9a-f]{32}")
REASON_CODES = ("timeout", "model_not_configured", "model_error")


class Mark(BaseModel):
    target: str = Field(max_length=200)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    note: str = Field(max_length=2000)


class Checkpoint(BaseModel):
    """One autosave / pause / resume / submit request. `skill` names the section the client
    believes is open: a PUT aimed at an already submitted section is refused even when the
    revision happens to match."""

    revision: int
    skill: Literal["reading", "listening", "writing", "speaking"]
    cursor: int
    answers: dict[str, str]
    marks: list[Mark] = Field(max_length=500)
    audio_progress: dict[str, float] = Field(default_factory=dict, max_length=4)
    confirm_submit: bool = False
    timer_action: Literal["pause", "resume"] | None = None


LISTENING_ORDER = ("ls-cooking-class", "ls-river-volunteers", "ls-metro-project", "ls-urban-heat")


def repair_listening(s):
    """Upgrade unsubmitted, rotated snapshots; answers and annotations follow question IDs."""
    if "listening" in s["scores"]:
        return False
    old = s["paper"]["listening"]
    groups = tuple(dict.fromkeys(q["group"] for q in old))
    if groups == LISTENING_ORDER:
        return False
    by_group = {group: [q for q in old if q["group"] == group] for group in groups}
    for q in build_paper(s["number"])["listening"]:
        if q["group"] not in groups:
            by_group.setdefault(q["group"], []).append(q)
    new = [q for group in LISTENING_ORDER for q in by_group[group]]
    index = {(q["group"], q["question_id"]): i for i, q in enumerate(new)}
    remap = {i: index.get((q["group"], q["question_id"])) for i, q in enumerate(old)}
    answers = s["answers"].get("listening", {})
    marks = s["marks"].get("listening", [])
    # Retain original work, including any questions from the retired VOA section.
    s["previous_listening"] = dict(questions=old, answers=answers, marks=marks, cursor=s["cursor"])
    s["answers"]["listening"] = {
        str(remap[int(k)]): value for k, value in answers.items() if remap.get(int(k)) is not None
    }
    kept = []
    for mark in marks:
        target = mark["target"]
        if target.startswith("q") and target[1:].isdigit():
            pos = remap.get(int(target[1:]))
            if pos is not None:
                kept.append(dict(mark, target=f"q{pos}"))
        elif target in LISTENING_ORDER:
            kept.append(mark)
    s["marks"]["listening"] = kept
    if s["skill"] == "listening":
        s["cursor"] = remap.get(s["cursor"]) or 0
    s["paper"]["listening"] = new
    s["revision"] += 1
    return True


def _is_approved(item) -> bool:
    return item.get("verification", {}).get("status") == "approved"


def build_paper(number):
    return build_paper_with_meta(number)[0]


def build_paper_with_meta(number):
    """(paper, draft_items): draft_items is True when any bank item on the paper has no approved
    verification (only possible with ALLOW_DRAFT_BANK=1)."""
    draft_items = False

    def bank(skill):
        items = json.loads((ROOT / f"data/bank/{skill}.json").read_text(encoding="utf8"))
        allowed = [
            item
            for item in items
            if item.get("source")
            and item.get("license")
            and (drafts_enabled() or item.get("verification", {}).get("status") == "approved")
        ]
        if not allowed:
            raise ValueError(f"Ngân hàng {skill} chưa có đề đủ điều kiện.")
        return allowed

    def used(*items):
        nonlocal draft_items
        draft_items = draft_items or not all(_is_approved(item) for item in items)

    paper = {}
    for skill, count in (("listening", 4), ("reading", 3)):
        bank_items = bank(skill)
        if skill == "listening":
            # These four recordings form the ordered conversation/talk sequence.
            items = sorted(
                (item for item in bank_items if item.get("mock_listening_part")),
                key=lambda item: item["mock_listening_part"],
            )
            if [item["mock_listening_part"] for item in items] != [1, 2, 3, 4] or any(
                len(item["questions"]) != 10 or not item.get("audio_url") for item in items
            ):
                raise ValueError("Listening cần bốn phần theo thứ tự, mỗi phần có audio và 10 câu.")
        else:
            items = [bank_items[((number - 1) * count + i) % len(bank_items)] for i in range(count)]
        used(*items)
        questions = []
        for item in items:
            for q in item["questions"]:
                questions.append(
                    dict(
                        q,
                        material=item.get("passage", ""),
                        audio=item.get("audio_url"),
                        group=item["item_id"],
                        topic=item["topic"],
                    )
                )
        if skill == "reading" and not all(
            READING_QUESTIONS_MIN <= len(item["questions"]) <= READING_QUESTIONS_MAX
            for item in items
        ):
            raise ValueError("Mỗi bài đọc của đề Reading cần 8–13 câu (ba bài, tổng 24–39 câu).")
        paper[skill] = questions
    paper["writing"] = []
    for task in ("task1", "task2"):
        item = [x for x in bank("writing") if x["task_type"] == task][number - 1]
        used(item)
        paper["writing"].append(
            dict(
                question_text=item["prompt"],
                charts=item.get("charts", []),
                material="",
                topic=task,
                group=item["item_id"],
            )
        )
    item = bank("speaking")[number - 1]
    used(item)
    cue = item["cue_card"]
    paper["speaking"] = [
        dict(question_text=q, material="", topic=part, group=part)
        for part, pool in [
            ("Part 1", item["part1"]),
            ("Part 2", [cue["prompt"] + "\n" + "\n".join(cue["bullets"])]),
            ("Part 3", item["part3_question_pool"]),
        ]
        for q in pool
    ]
    return paper, draft_items


def overall_of(scores):
    """Overall band by code: the rounded mean of the four section bands, else None."""
    values = [scores.get(skill) for skill in SKILLS]
    if any(value is None for value in values):
        return None
    return round_half(sum(values) / 4)


def public_view(s):
    skill = s["skill"]
    result = {
        k: s[k]
        for k in (
            "id",
            "number",
            "skill",
            "remaining",
            "paused",
            "cursor",
            "revision",
            "pending",
            "summary",
            "messages",
        )
    }
    result["audio_progress"] = s.get("audio_progress", {})
    result["scores"] = s["scores"] if skill == "done" else {}
    result["overall"] = overall_of(s["scores"])
    # Rule 1.5.2: every band on screen carries the estimate label (the UI shows it verbatim).
    result["disclaimer"] = DISCLAIMER
    result["run_id"] = s.get("run_id")
    result["draft_items"] = bool(s.get("draft_items"))
    result["compaction_count"] = s.get("compaction_count", 0)
    result["pending_reasons"] = dict(s.get("pending_reasons", {}))
    result["questions"] = [
        {
            k: v
            for k, v in q.items()
            if k in {"topic", "material", "audio", "question_text", "options", "charts", "group", "heading", "task_instruction"}
        }
        for q in s["paper"].get(skill, [])
    ]
    # Sessions snapshot the original prompts. Normalize older Reading snapshots for display.
    if skill == "reading":
        for question in result["questions"]:
            if question.get("task_instruction"):
                continue
            match = re.fullmatch(
                r"([^.!?]+\.) (Choose [^.]+ from the passage for your answer\.) (.+)",
                question["question_text"],
            )
            if match:
                task, limit, question["question_text"] = match.groups()
                task = task.replace("the sentence.", "the sentences.").replace("the question.", "the questions.")
                question["task_instruction"] = task + " " + limit.replace("your answer.", "each answer.")
    result["answers"] = s["answers"].get(skill, {})
    result["marks"] = s["marks"].get(skill, [])
    return result


class ExamStore:
    def __init__(self, path=None, clock=time.time, trace_dir=None, summariser=None):
        self.path = Path(path or ROOT / "runtime/mock.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self.trace_dir = Path(trace_dir) if trace_dir else ROOT / "runtime" / "traces"
        self.summariser = summariser  # None = rule-based; see summarise_rule_based
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS exams(id TEXT PRIMARY KEY, body TEXT NOT NULL, paper TEXT NOT NULL)"
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(exams)")}
            if "updated_at" not in columns:
                db.execute("ALTER TABLE exams ADD COLUMN updated_at REAL")
            # Retention uses wall-clock time, not the (possibly simulated) exam clock.
            db.execute("UPDATE exams SET updated_at=? WHERE updated_at IS NULL", (time.time(),))
        self.purge_expired()

    # ---- traces (metadata only: ids, revisions, counts; never answers or essays) ----------
    def trace_for(self, run_id):
        return Trace(directory=self.trace_dir, run_id=run_id)

    def emit(self, run_id, events):
        """Write events to the exam's trace. A failing disk never fails the learner's request."""
        if not run_id:
            return
        try:
            trace = self.trace_for(run_id)
            for name, metadata in events:
                trace.emit(name, **metadata)
        except Exception:  # noqa: BLE001 - tracing is best effort
            log.warning("mock exam trace write failed", exc_info=True)

    def _delete_traces(self, run_ids):
        for run_id in run_ids:
            if isinstance(run_id, str) and HEX32.fullmatch(run_id):
                (self.trace_dir / f"{run_id}.jsonl").unlink(missing_ok=True)

    # ---- retention + deletion ----------------------------------------------------------
    def purge_expired(self, now=None):
        """Delete exams (and their traces) untouched for RETENTION_SECONDS; returns the count."""
        cutoff = (time.time() if now is None else now) - RETENTION_SECONDS
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            rows = db.execute("SELECT body FROM exams WHERE updated_at < ?", (cutoff,)).fetchall()
            db.execute("DELETE FROM exams WHERE updated_at < ?", (cutoff,))
        self._delete_traces(json.loads(body).get("run_id") for (body,) in rows)
        return len(rows)

    def delete_by_ids(self, ids) -> int:
        """Delete these exams and their traces; returns how many existed."""
        count, run_ids = 0, []
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            for exam_id in ids:
                row = db.execute("SELECT body FROM exams WHERE id=?", (exam_id,)).fetchone()
                if row:
                    run_ids.append(json.loads(row[0]).get("run_id"))
                count += db.execute("DELETE FROM exams WHERE id=?", (exam_id,)).rowcount
        self._delete_traces(run_ids)
        return count

    def exists(self, key) -> bool:
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT 1 FROM exams WHERE id=?", (key,)).fetchone() is not None

    def pending_sessions(self):
        with closing(sqlite3.connect(self.path)) as db:
            return [
                key
                for (key,) in db.execute(
                    "SELECT id FROM exams WHERE json_array_length(body, '$.pending') > 0"
                )
            ]

    def create(self, number):
        if number not in (1, 2, 3):
            raise ValueError("Đề không tồn tại.")
        paper, draft_items = build_paper_with_meta(number)
        s = dict(
            id=secrets.token_urlsafe(24),
            run_id=uuid4().hex,
            number=number,
            paper=paper,
            draft_items=draft_items,
            order=SKILLS,
            skill=SKILLS[0],
            paused=False,
            remaining=MINUTES[SKILLS[0]] * 60,
            tick=self.clock(),
            revision=0,
            cursor=0,
            answers={},
            marks={},
            scores={},
            pending=[],
            pending_reasons={},
            messages=[],
            summary={},
            compaction_count=0,
            leases={},
        )
        with closing(sqlite3.connect(self.path)) as db, db:
            body = {k: v for k, v in s.items() if k != "paper"}
            db.execute(
                "INSERT INTO exams(id, body, paper, updated_at) VALUES (?,?,?,?)",
                (s["id"], json.dumps(body), json.dumps(s["paper"]), time.time()),
            )
        self.emit(s["run_id"], [("run_started", {
            "use_case": "UC09", "paper": number, "draft_items": draft_items})])
        return public_view(s)

    def update(self, key, action):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT body, paper FROM exams WHERE id=?", (key,)).fetchone()
            if not row:
                raise KeyError(key)
            state = json.loads(row[0])
            state["paper"] = json.loads(row[1])
            if "paused" not in state:
                state["paused"] = False
                state["remaining"] += {"listening": 600, "speaking": 60}.get(state["skill"], 0)
            state.setdefault("run_id", uuid4().hex)  # exams created before tracing existed
            reordered = repair_listening(state)
            if reordered:
                db.execute("UPDATE exams SET paper=? WHERE id=?", (json.dumps(state["paper"]), key))
            result = action(state)
            del state["paper"]
            db.execute(
                "UPDATE exams SET body=?, updated_at=? WHERE id=?",
                (json.dumps(state), time.time(), key),
            )
            return result

    def reopen(self, key):
        run = []

        def restore(s):
            # Resume from the last durable heartbeat after closing the browser.
            s["tick"] = self.clock()
            run.append(s["run_id"])
            return public_view(s)

        view = self.update(key, restore)
        self.emit(run[0], [("reopened", {"skill": view["skill"], "revision": view["revision"],
                                         "paused": view["paused"]})])
        return view

    def save(self, key, request):
        events, run = [], []

        def apply(s):
            events.clear()  # an action may be retried by the caller; never keep stale events
            run[:] = [s["run_id"]]
            skill = s["skill"]
            if skill == "done" or getattr(request, "skill", skill) != skill:
                raise ValueError(
                    "Phần thi này đã nộp hoặc không còn mở. Mở lại để tải checkpoint mới nhất."
                )
            if request.revision != s["revision"]:
                raise ValueError("Phiên đã thay đổi. Mở lại để tải checkpoint mới nhất.")
            if request.timer_action and request.confirm_submit:
                raise ValueError("Hãy nộp và tạm dừng bằng hai thao tác riêng.")
            if s["paused"]:
                if request.timer_action != "resume":
                    raise ValueError("Phiên đang tạm dừng.")
                s.update(paused=False, tick=self.clock(), revision=s["revision"] + 1)
                events.append(("resumed", {"skill": skill, "revision": s["revision"]}))
                return public_view(s)
            if request.timer_action == "resume":
                raise ValueError("Phiên đang chạy.")
            now = self.clock()
            s["remaining"] = max(0, s["remaining"] - max(0, now - s["tick"]))
            questions = s["paper"][skill]
            if not 0 <= request.cursor < len(questions) or any(
                k not in {str(i) for i in range(len(questions))} for k in request.answers
            ):
                raise ValueError("Câu hỏi không hợp lệ.")
            if skill == "listening":
                progress = s.setdefault("audio_progress", {})
                groups = {q["group"] for q in questions}
                for group, seconds in request.audio_progress.items():
                    if group not in groups or not 0 <= seconds <= 86400:
                        raise ValueError("Vị trí audio không hợp lệ.")
                    progress[group] = max(progress.get(group, 0), seconds)
            if s["remaining"] > 0:
                s["answers"][skill] = request.answers
                s["marks"][skill] = [m.model_dump() for m in request.marks]
                s["cursor"] = request.cursor
            s["paused"] = request.timer_action == "pause"
            s["tick"] = now
            s["revision"] += 1
            events.append(("checkpoint_saved", {
                "skill": skill, "revision": s["revision"],
                "answered": sum(1 for v in s["answers"].get(skill, {}).values() if v)}))
            if s["paused"]:
                events.append(("paused", {"skill": skill, "revision": s["revision"]}))
            if request.confirm_submit:
                events.append(("submit_confirmed", {"skill": skill}))
                if skill in SKILLS[:2]:
                    correct = 0
                    for i, q in enumerate(questions):
                        value = s["answers"].get(skill, {}).get(str(i), "")
                        if q["question_type"] == "short_answer":
                            correct += score_item(q, {"text": value})
                        else:
                            correct += bool(value and value == q["answer_key"])
                    s["scores"][skill] = round_half(9 * correct / len(questions))
                    events.append(("section_scored", {"skill": skill,
                                                      "band": s["scores"][skill]}))
                else:
                    s["pending"].append(skill)
                order = s.get("order", LEGACY_ORDER)
                idx = order.index(skill) + 1
                s.update(
                    skill=order[idx] if idx < 4 else "done",
                    cursor=0,
                    remaining=60 * MINUTES[order[idx]] if idx < 4 else 0,
                )
            return public_view(s)

        view = self.update(key, apply)
        self.emit(run[0], events)
        return view

    def chat(self, key, message):
        events, run = [], []

        def apply(s):
            events.clear()
            run[:] = [s["run_id"]]
            return chat(s, message, events=events, summariser=self.summariser)

        view = self.update(key, apply)
        self.emit(run[0], events)
        return view


def _plain(text):
    """Lower-case, accents and Vietnamese đ removed: "Đáp án" and "dap an" compare equal."""
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


ANSWER_REQUEST = re.compile(
    r"dap an|\banswers?\b|\bkeys?\b|\bsolutions?\b|(?:cau )?tra loi dung|"
    r"loi giai|bai giai|giai dap|correct (?:answer|option|choice)|right answer|"
    r"cho (?:minh )?xem.*(?:dap|giai|answer|key)|which (?:one )?is (?:correct|right)"
)


def is_answer_request(message):
    """True when the learner asks for the answers/key of the test (the companion refuses)."""
    return bool(ANSWER_REQUEST.search(_plain(message)))


def summarise_rule_based(s):
    """Default summariser: a deterministic summary built from the exam state (no LLM)."""
    return dict(
        goal="Hoàn thành bốn kỹ năng",
        constraints="175 phút; xác nhận trước khi nộp",
        completed=[x for x in s.get("order", LEGACY_ORDER) if x in s["scores"] or x in s["pending"]],
        current=f"{s['skill']}, câu {s['cursor'] + 1}",
        risks_and_next="Chấm lại: " + ", ".join(s["pending"]) if s["pending"] else "Tiếp tục theo đồng hồ.",
    )


def chat(s, message, events=None, summariser=None):
    """Companion reply by rules. `summariser(state) -> dict` is pluggable (an LLM can be wrapped
    here later); whatever it returns must pass validate_summary or the rule-based summary is used."""
    reply = (
        "Đáp án được giữ kín trong phiên thi. Bạn có thể xem thời gian còn lại trên đồng hồ."
        if s["skill"] != "done"
        else "Phiên thi đã kết thúc. Xem bảng điểm và trạng thái chờ chấm."
    )
    question = message.casefold()
    if s["skill"] != "done" and not is_answer_request(message):
        if any(word in question for word in ("giờ", "phút", "time", "lâu")):
            seconds = int(s["remaining"])
            reply = f"Phần {s['skill']} còn {seconds // 60} phút {seconds % 60} giây."
        elif any(word in question for word in ("nghỉ", "đóng", "lưu", "tiếp tục")):
            reply = "Bấm Tạm dừng để lưu bài và dừng đồng hồ. Bấm Tiếp tục khi sẵn sàng."
        else:
            sequence = ", ".join(k.title() for k in s.get("order", LEGACY_ORDER))
            reply = f"Thi theo thứ tự {sequence}. Hãy kiểm tra bài trước khi xác nhận nộp. Phần đã nộp sẽ khóa."
    s["messages"].append([message, reply])
    if len(s["messages"]) > 6:
        source, summary = "rule", None
        if summariser is not None:
            try:
                summary = summariser(s)
                validate_summary(summary)
                source = "custom"
            except Exception as exc:  # noqa: BLE001 - any bad summariser falls back to rules
                if events is not None:
                    events.append(("compaction_rejected", {"error_type": type(exc).__name__}))
                summary = None
        if summary is None:
            summary = summarise_rule_based(s)
            validate_summary(summary)  # a bug in the rules must fail loudly, not store junk
        dropped = len(s["messages"]) - 2
        s["summary"] = summary
        s["messages"] = s["messages"][-2:]
        s["compaction_count"] = s.get("compaction_count", 0) + 1
        if events is not None:
            events.append(("compaction_done", {
                "compaction_count": s["compaction_count"], "summary_source": source,
                "dropped_messages": dropped}))
    return public_view(s)


def validate_summary(summary):
    """The 5-field check: exactly these fields, `completed` a list of strings, every other field a
    non-empty string of at most SUMMARY_TEXT_MAX characters."""
    if not isinstance(summary, dict) or summary.keys() != SUMMARY_FIELDS:
        raise ValueError("Thiếu trường tóm tắt.")
    completed = summary["completed"]
    if not isinstance(completed, list) or not all(isinstance(x, str) and x for x in completed):
        raise ValueError("Trường completed phải là danh sách chuỗi.")
    for field in SUMMARY_FIELDS - {"completed"}:
        value = summary[field]
        if not isinstance(value, str) or not value.strip() or len(value) > SUMMARY_TEXT_MAX:
            raise ValueError(f"Trường {field} của tóm tắt không hợp lệ.")
