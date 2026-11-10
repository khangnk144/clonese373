"""VocabCoach: LLM chỉ sinh nội dung thẻ; lịch ôn, kiểm tra và chấm do code xử lý."""

import json
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent.config import ROOT
from agent.srs import grader
from agent.srs.sentence_judge import apply_verdict, judge_sentence, parse_json
from agent.srs.store import DuplicateCardError, SrsError
from agent.srs.tools import SrsTools
from agent.srs.topic import SYSTEM_PROMPT as TOPIC_PROMPT
from agent.srs.topic import request_suggestions
from agent.srs.validators import contains_target, find_spans

SKILL_PATH = ROOT / "skills" / "vocab-coach" / "SKILL.md"
SKILL_VERSION = 3
BLANK = "_____"


class CardGenerationError(RuntimeError):
    pass


class CardDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    word: str = Field(min_length=1, max_length=60)
    part_of_speech: str = Field(min_length=1, max_length=20)
    meaning_vi: str = Field(min_length=1, max_length=300)
    collocations: list[str] = Field(min_length=1, max_length=6)
    example: str = Field(min_length=10, max_length=300)
    forms: list[str] = Field(max_length=8)


class VocabCoach:
    def __init__(self, model, tools: SrsTools, trace):
        self.model, self.tools, self.trace = model, tools, trace
        self.skill = None

    def load_skill(self) -> str:
        if self.skill is None:
            self.skill = SKILL_PATH.read_text(encoding="utf-8")
            self.trace.emit("skill_loaded", skill="vocab-coach", version=SKILL_VERSION)
        return self.skill

    # ---- tạo thẻ --------------------------------------------------------------------------
    def generate_card(self, word: str, context: str | None = None) -> CardDraft:
        skill = self.load_skill()
        payload = {"word": word, "context": context or ""}
        messages = [
            {"role": "system", "content": skill + "\nChỉ trả về JSON đúng Contract."},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
        problem = ""
        for attempt in (1, 2):
            raw = self.model.complete(messages, self.trace, schema=CardDraft.model_json_schema())
            try:
                draft = CardDraft.model_validate(parse_json(raw))
                if not contains_target(draft.example, word):
                    raise ValueError(f"Câu ví dụ không chứa từ «{word}».")
                return draft.model_copy(update={"word": word.strip()})
            except (ValueError, ValidationError) as exc:
                problem = str(exc)[:200]
                self.trace.emit("schema_repair", attempt=attempt, reason="card_draft_invalid")
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"Lỗi: {problem}. Hãy sinh lại JSON đúng Contract, "
                                                f"câu ví dụ phải chứa «{word}» ở dạng gốc hoặc "
                                                f"dạng chia thông dụng của nó."},
                ]
        raise CardGenerationError(
            "Không sinh được thẻ hợp lệ cho từ này. Bạn có thể tự nhập nghĩa và câu ví dụ.")

    # ---- gợi ý từ theo chủ đề --------------------------------------------------------------
    def suggest_words(self, topic: str) -> dict:
        """Model gợi ý, code lọc lại; thẻ đã có của người học hiện tại được đánh dấu `already_added`."""
        topic = topic.strip()
        if not topic:
            raise SrsError("Hãy nhập chủ đề.")
        system = self.load_skill() + "\n" + TOPIC_PROMPT
        try:
            kept, suggested = request_suggestions(self.model, self.trace, system, topic)
        except ValueError as exc:  # đầu ra sai sau khi đã sinh lại: báo lỗi rõ, không tự bịa gợi ý
            raise CardGenerationError(str(exc)) from None
        suggestions = [
            {**item.model_dump(),
             "already_added": self.tools.store.find_by_word(self.tools.learner_id, item.word)
             is not None}
            for item in kept
        ]
        self.trace.emit("topic_suggested", suggested=suggested, kept=len(suggestions),
                        already_added=sum(s["already_added"] for s in suggestions))
        return {"topic": topic, "suggestions": suggestions}

    @staticmethod
    def duplicate_outcome(existing: dict) -> dict:
        return {"status": "duplicate", "card": existing, "message": (
            f"Từ «{existing['word']}» đã có trong bộ thẻ (nghĩa: {existing['meaning']}, "
            f"đến hạn ôn: {existing['due_date']}). Muốn thêm nghĩa khác, hãy tự nhập "
            f"nghĩa và câu ví dụ.")}

    def find_duplicate(self, word: str) -> dict | None:
        """Nghĩa do model diễn đạt khác nhau mỗi lần nên ràng buộc UNIQUE không bắt được trùng;
        kiểm tra theo từ trước khi gọi model (đỡ tốn lượt gọi)."""
        existing = self.tools.store.find_by_word(self.tools.learner_id, word)
        if not existing:
            return None
        self.trace.emit("duplicate_detected", card_id=existing["card_id"])
        return self.duplicate_outcome(existing)

    def add_word(self, word: str, context: str | None = None, source: str = "manual") -> dict:
        """Sinh nội dung bằng model rồi lưu bằng tool; xử lý thẻ trùng mà không làm hỏng phiên."""
        duplicate = self.find_duplicate(word)
        if duplicate:
            return duplicate
        draft = self.generate_card(word, context)
        # `forms` của model bị bỏ qua: bảng bất quy tắc đã đủ, và không để model đưa từ lạ vào.
        return self.add_manual(draft.word, draft.meaning_vi, draft.example, draft.collocations,
                               [], source, unique_word=True)

    def add_manual(self, word, meaning, example, collocations=None, forms=None,
                   source="manual", unique_word=False) -> dict:
        try:
            card = self.tools.srs_add_card(word, meaning, example, collocations, forms, source,
                                           unique_word=unique_word)
        except DuplicateCardError as exc:
            if unique_word:  # hai lượt thêm đồng thời cùng một từ: thua cuộc đua thì báo trùng
                return self.duplicate_outcome(exc.card)
            return {"status": "duplicate", "message": str(exc), "card": exc.card}
        return {"status": "added", "card": card}

    # ---- buổi ôn ---------------------------------------------------------------------------
    @staticmethod
    def question_kind(card: dict) -> str:
        return "fill" if card["repetitions"] % 2 == 0 else "use"

    @staticmethod
    def build_question(card: dict) -> dict:
        kind = VocabCoach.question_kind(card)
        if kind == "fill":
            prompt = card["example"]
            # Che mọi lần xuất hiện (từ cuối về đầu để vị trí còn đúng), không thì lộ đáp án.
            for start, end in reversed(find_spans(prompt, card["word"], card["forms"])):
                prompt = prompt[:start] + BLANK + prompt[end:]
            return {"card_id": card["card_id"], "kind": "fill", "prompt": prompt,
                    "hint": f"Nghĩa: {card['meaning']}", "instruction": "Điền từ còn thiếu."}
        return {"card_id": card["card_id"], "kind": "use",
                "prompt": f"Viết một câu tiếng Anh có dùng từ «{card['word']}».",
                "hint": f"Nghĩa: {card['meaning']}",
                "instruction": "Đặt một câu đầy đủ, tự nghĩ, không chép lại ví dụ."}

    def next_question(self, on: date | None = None) -> dict:
        due = self.tools.srs_get_due(on=on)
        if not due:
            return {"done": True, "remaining": 0, "question": None}
        return {"done": False, "remaining": len(due), "question": self.build_question(due[0])}

    def submit_answer(self, card_id: str, kind: str, answer: str,
                      on: date | None = None) -> dict:
        card = self.tools.store.get_card(self.tools.learner_id, card_id)
        if kind != self.question_kind(card):
            raise SrsError("Loại câu hỏi không khớp với thẻ này.")
        result = grader.grade(card, kind, answer)
        if kind == "use" and result.label == "correct":
            verdict = None
            if self.model is None:  # không có model thì không xét được nghĩa; nói rõ cho người học
                self.trace.emit("sentence_judge_unavailable", reason="no_model")
            else:
                verdict = judge_sentence(self.model, self.trace, card["word"], card["meaning"],
                                         answer)
            result = apply_verdict(result, verdict, no_model=self.model is None)
        updated = self.tools.srs_review(card_id, result.quality, on)
        remaining = len(self.tools.srs_get_due(on=on))
        return {
            "label": result.label, "quality": result.quality, "feedback": result.feedback,
            "word": card["word"], "example": card["example"],
            "card": {"card_id": card_id, "due_date": updated["due_date"],
                     "interval": updated["interval"], "ease": updated["ease"],
                     "repetitions": updated["repetitions"]},
            "remaining": remaining,
        }
