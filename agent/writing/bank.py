"""Writing question bank loader; draft gate and provenance rules mirror agent.bank."""

import hashlib
import json
from pathlib import Path

from agent.bank import drafts_enabled
from agent.config import ROOT
from agent.writing.bank_validation import validate_writing_bank


def load_writing_bank(path: Path | None = None, *, allow_drafts: bool | None = None):
    path = path or ROOT / "data/bank/writing.json"
    return validate_writing_bank(
        json.loads(path.read_text(encoding="utf-8")),
        allow_drafts=drafts_enabled() if allow_drafts is None else allow_drafts,
    )


def writing_get_item(item_id):
    for item in load_writing_bank():
        if item["item_id"] == item_id:
            return item
    raise ValueError("Không tìm thấy đề Writing.")


def writing_bank_version(item):
    digest = hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return "writing-bank-v1:" + digest[:12]
