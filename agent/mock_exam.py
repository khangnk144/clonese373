"""Durable four-skill practice exams. Only public_view crosses the learner boundary."""

import json
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from agent.bank import drafts_enabled
from agent.config import ROOT
from agent.placement.scoring import round_half, score_item

LEGACY_ORDER = ("listening", "reading", "writing", "speaking")
SKILLS = ("reading", "listening", "writing", "speaking")
MINUTES = {"reading": 60, "listening": 40, "writing": 60, "speaking": 15}
SUMMARY_FIELDS = {"goal", "constraints", "completed", "current", "risks_and_next"}


LISTENING_ORDER = ("ls-cooking-class", "ls-river-volunteers", "ls-metro-project", "ls-urban-heat")


# UC-09 booking form. Prompts follow the order of the recorded conversation.
BOOKING_FIELDS = {
    "ls-cooking-class-q1": ("Class chosen: the ______ class", "morning"),
    "ls-cooking-class-q2": ("Name: Daniel ______", "Hartley"),
    "ls-cooking-class-q3": ("Hotel in Hội An: the Garden ______ Hotel", "Palm"),
    "ls-cooking-class-q4": ("Number of people: ______", "2"),
    "ls-cooking-class-q5": ("Student price per person: $______", "$30"),
    "ls-cooking-class-q6": ("Dietary requirement: Daniel’s sister does not eat ______.", "meat"),
    "ls-cooking-class-q7": ("Fish soup: a speciality of ______ Vietnam", "central"),
    "ls-cooking-class-q8": ("Bring a ______ for the market visit.", "hat"),
    "ls-cooking-class-q9": ("Kitchen location: on a small ______ across the bridge", "farm"),
    "ls-cooking-class-q10": ("Recommended by: the hotel ______", "receptionist"),
}


def booking_form(questions, answers):
    changed = False
    for i, q in enumerate(questions):
        if q["question_id"] not in BOOKING_FIELDS:
            continue
        prompt, key = BOOKING_FIELDS[q["question_id"]]
        if q["question_text"] == prompt:
            continue
        index = str(i)
        if index in answers and answers[index].strip().casefold() == q["answer_key"].casefold():
            answers[index] = key.lstrip("$")
        q.update(
            question_text=prompt,
            answer_key=key,
            question_type="short_answer",
            options=[],
            word_limit=1,
        )
        changed = True
    return changed


# Each block follows the recording. Earlier questions in the metro discussion
# retain their original multiple-choice format.
LISTENING_NOTES = {
    "ls-river-volunteers": (1, (
        ("The group was founded by university ______.", "students", "The volunteer group"),
        ("About ______ volunteers attend on a typical weekend.", "60", ""),
        ("Look for the blue ______ at the park entrance.", "flag", ""),
        ("Wear closed ______ to protect against broken glass.", "shoes", "Working on the riverbank"),
        ("Number of volunteers per team: ______", "5", ""),
        ("Minimum number of clean-ups completed by a team leader: ______", "10", ""),
        ("Selling bottles pays for drinking water and ______.", "snacks", ""),
        ("Report dangerous objects to the team ______.", "leader", "Safety and outreach"),
        ("School programme contact: ______", "Minh", ""),
        ("Collection target this year, in tonnes: ______", "15", ""),
    )),
    "ls-metro-project": (5, (
        ("Individual interviews should last ______ minutes.", "20", "Revising the research plan"),
        ("Maximum number of survey questions: ______", "15", ""),
        ("Define terms because students disagreed about ride-hailing ______.", "motorbikes", ""),
        ("Most pilot respondents studied ______.", "business", ""),
        ("Distribute questionnaires near two different ______.", "stations", ""),
        ("Recruit interviewees with help from the student ______.", "union", ""),
    )),
    "ls-urban-heat": (1, (
        ("The temperature gap between urban and rural areas often peaks at ______.", "night", "Patterns and causes"),
        ("Dark road surfaces absorb heat because they reflect little ______.", "sunlight", ""),
        ("Vegetation cools the surrounding air through ______.", "evapotranspiration", ""),
        ("Narrow streets lined with tall buildings form urban ______ that obstruct airflow.", "canyons", ""),
        ("Hot nights leave the body little opportunity to ______.", "recover", "Health and energy demand"),
        ("Greater demand for air conditioning increases ______ consumption.", "electricity", ""),
        ("Lighter paving can reflect heat onto nearby walls and ______.", "pedestrians", "Cooling strategies"),
        ("In Singapore, developers replace lost greenery with ______ on roofs and walls.", "gardens", ""),
        ("Planners can preserve ventilation ______ to carry cooler air into the city.", "corridors", ""),
        ("Buildings along waterways must allow the ______ to pass through.", "breeze", ""),
    )),
}


def apply_listening_notes(questions):
    changed = False
    for q in questions:
        block = LISTENING_NOTES.get(q["group"])
        if not block:
            continue
        start, fields = block
        offset = int(q["question_id"].rsplit("-q", 1)[1]) - start
        if offset < 0:
            continue
        stem, answer, heading = fields[offset]
        rule = "ONE WORD ONLY" if q["group"] == "ls-urban-heat" else "ONE WORD AND/OR A NUMBER"
        prompt = f"Complete the notes. Write {rule} for the answer. {stem}"
        if q["question_text"] != prompt:
            q.update(question_text=prompt, question_type="short_answer", options=[],
                     answer_key=answer, word_limit=1, heading=heading)
            changed = True
    return changed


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


def build_paper(number):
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

    paper = {}
    for skill, count in (("listening", 4), ("reading", 3)):
        bank_items = bank(skill)
        if skill == "listening":
            # These four recordings form the ordered conversation/talk sequence.
            by_id = {item["item_id"]: item for item in bank_items}
            sections = LISTENING_ORDER
            if any(section not in by_id for section in sections):
                raise ValueError("Ngân hàng Listening chưa có đủ bốn phần được phép sử dụng.")
            items = [by_id[section] for section in sections]
        else:
            items = [bank_items[((number - 1) * count + i) % len(bank_items)] for i in range(count)]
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
        if skill == "listening":
            booking_form(questions, {})
            apply_listening_notes(questions)
        paper[skill] = questions
    paper["writing"] = []
    for task in ("task1", "task2"):
        item = [x for x in bank("writing") if x["task_type"] == task][number - 1]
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
    return paper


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
    result["overall"] = round_half(sum(s["scores"].values()) / 4) if len(s["scores"]) == 4 else None
    result["questions"] = [
        {
            k: v
            for k, v in q.items()
            if k in {"topic", "material", "audio", "question_text", "options", "charts", "group", "heading"}
        }
        for q in s["paper"].get(skill, [])
    ]
    result["answers"] = s["answers"].get(skill, {})
    result["marks"] = s["marks"].get(skill, [])
    return result


class ExamStore:
    def __init__(self, path=None, clock=time.time):
        self.path = Path(path or ROOT / "runtime/mock.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS exams(id TEXT PRIMARY KEY, body TEXT NOT NULL, paper TEXT NOT NULL)"
            )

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
        s = dict(
            id=secrets.token_urlsafe(24),
            number=number,
            paper=build_paper(number),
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
            messages=[],
            summary={},
            leases={},
        )
        with closing(sqlite3.connect(self.path)) as db, db:
            body = {k: v for k, v in s.items() if k != "paper"}
            db.execute(
                "INSERT INTO exams VALUES (?,?,?)",
                (s["id"], json.dumps(body), json.dumps(s["paper"])),
            )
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
            reordered = repair_listening(state)
            revised = "listening" not in state["scores"] and booking_form(
                state["paper"]["listening"], state["answers"].get("listening", {})
            )
            if state["skill"] == "reading" and "listening" not in state["scores"]:
                revised = apply_listening_notes(state["paper"]["listening"]) or revised
            if revised:
                state["revision"] += 1
            if reordered or revised:
                db.execute("UPDATE exams SET paper=? WHERE id=?", (json.dumps(state["paper"]), key))
            result = action(state)
            del state["paper"]
            db.execute("UPDATE exams SET body=? WHERE id=?", (json.dumps(state), key))
            return result

    def reopen(self, key):
        def restore(s):
            # Resume from the last durable heartbeat after closing the browser.
            s["tick"] = self.clock()
            return public_view(s)

        return self.update(key, restore)

    def save(self, key, request):
        def apply(s):
            skill = s["skill"]
            if skill == "done" or request.revision != s["revision"]:
                raise ValueError("Phiên đã thay đổi. Mở lại để tải checkpoint mới nhất.")
            if request.timer_action and request.confirm_submit:
                raise ValueError("Hãy nộp và tạm dừng bằng hai thao tác riêng.")
            if s["paused"]:
                if request.timer_action != "resume":
                    raise ValueError("Phiên đang tạm dừng.")
                s.update(paused=False, tick=self.clock(), revision=s["revision"] + 1)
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
            if request.confirm_submit:
                if skill in SKILLS[:2]:
                    correct = 0
                    for i, q in enumerate(questions):
                        value = s["answers"][skill].get(str(i), "")
                        if q["question_type"] == "short_answer":
                            correct += score_item(q, {"text": value})
                        else:
                            correct += bool(value and value == q["answer_key"])
                    s["scores"][skill] = round_half(9 * correct / len(questions))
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

        return self.update(key, apply)


def chat(s, message):
    reply = (
        "Đáp án được giữ kín trong phiên thi. Bạn có thể xem thời gian còn lại trên đồng hồ."
        if s["skill"] != "done"
        else "Phiên thi đã kết thúc. Xem bảng điểm và trạng thái chờ chấm."
    )
    question = message.casefold()
    if s["skill"] != "done" and not any(word in question for word in ("đáp án", "answer")):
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
        summary = dict(
            goal="Hoàn thành bốn kỹ năng",
            constraints="175 phút; xác nhận trước khi nộp",
            completed=[
                x for x in s.get("order", LEGACY_ORDER) if x in s["scores"] or x in s["pending"]
            ],
            current=f"{s['skill']}, câu {s['cursor'] + 1}",
            risks_and_next="Chấm lại: " + ", ".join(s["pending"])
            if s["pending"]
            else "Tiếp tục theo đồng hồ.",
        )
        validate_summary(summary)
        s["summary"] = summary
        s["messages"] = s["messages"][-2:]
    return public_view(s)


def validate_summary(summary):
    if (
        summary.keys() != SUMMARY_FIELDS
        or not isinstance(summary["completed"], list)
        or not all(summary[k] for k in SUMMARY_FIELDS - {"completed"})
    ):
        raise ValueError("Thiếu trường tóm tắt.")
