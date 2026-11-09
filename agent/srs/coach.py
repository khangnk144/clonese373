"""VocabCoach: LLM chỉ sinh nội dung thẻ; lịch ôn, kiểm tra và chấm do code xử lý."""

import json
import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent.config import ROOT
from agent.srs import grader
from agent.srs.store import DuplicateCardError, SrsError
from agent.srs.tools import SrsTools
from agent.srs.validators import contains_target, find_surface

SKILL_PATH = ROOT / "skills" / "vocab-coach" / "SKILL.md"
SKILL_VERSION = 1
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


def parse_json(raw: str) -> dict:
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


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
                if not contains_target(draft.example, word, draft.forms):
                    raise ValueError(f"Câu ví dụ không chứa từ «{word}».")
                return draft.model_copy(update={"word": word.strip()})
            except (ValueError, ValidationError) as exc:
                problem = str(exc)[:200]
                self.trace.emit("schema_repair", attempt=attempt, reason="card_draft_invalid")
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": f"Lỗi: {problem}. Hãy sinh lại JSON đúng Contract, "
                                                f"câu ví dụ phải chứa «{word}»."},
                ]
        raise CardGenerationError(
            "Không sinh được thẻ hợp lệ cho từ này. Bạn có thể tự nhập nghĩa và câu ví dụ.")

    def add_word(self, word: str, context: str | None = None, source: str = "manual") -> dict:
        """Sinh nội dung bằng model rồi lưu bằng tool; xử lý thẻ trùng mà không làm hỏng phiên."""
        draft = self.generate_card(word, context)
        return self.add_manual(draft.word, draft.meaning_vi, draft.example, draft.collocations,
                               draft.forms, source)

    def add_manual(self, word, meaning, example, collocations=None, forms=None,
                   source="manual") -> dict:
        try:
            card = self.tools.srs_add_card(word, meaning, example, collocations, forms, source)
        except DuplicateCardError as exc:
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
            surface = find_surface(card["example"], card["word"], card["forms"])
            prompt = card["example"].replace(surface, BLANK, 1) if surface else card["example"]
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
