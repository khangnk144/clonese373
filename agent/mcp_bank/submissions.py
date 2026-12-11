"""submit_item: provenance checks and the pending-review queue.

The approved bank (data/bank/) is never written here. A valid proposal is appended to
`runtime/mcp/pending-items.jsonl` and stays out of every search until a person reviews it and adds it
to the bank by hand. The licence and source rules are the ones agent/bank.py enforces."""

import json
import re
import time
from pathlib import Path

from agent.bank import ALLOWED_LICENSES, ALLOWED_SOURCES
from agent.mcp_bank.catalog import SKILLS

ITEM_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
MAX_BYTES = 200_000
PENDING = "pending_human_review"


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _band_problem(bands) -> bool:
    return (not isinstance(bands, list) or len(bands) != 2
            or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in bands)
            or not 0 <= bands[0] <= bands[1] <= 9)


def refusal(item, known_ids: set[str]) -> str | None:
    """Reason code when the proposal must be refused, else None."""
    if not isinstance(item, dict):
        return "item_not_an_object"
    if len(json.dumps(item, ensure_ascii=False, default=str)) > MAX_BYTES:
        return "item_too_large"
    if not _text(item.get("source")):
        return "missing_source"
    if not _text(item.get("license")):
        return "missing_license"
    if item["license"] not in ALLOWED_LICENSES:
        return "license_not_allowed"
    if item["source"] not in ALLOWED_SOURCES:
        return "source_not_allowed"
    verification = item.get("verification") or {}
    if not isinstance(verification, dict):
        return "invalid_verification"
    if item["source"] == "llm_generated" and verification.get("status", PENDING) != PENDING:
        return "llm_draft_must_stay_pending"
    if item["source"] == "llm_generated_verified" and not (
            verification.get("status") == "approved"
            and _text(verification.get("reviewer")) and _text(verification.get("reviewed_at"))):
        return "verified_source_needs_recorded_approval"
    if not isinstance(item.get("item_id"), str) or not ITEM_ID.fullmatch(item["item_id"]):
        return "invalid_item_id"
    if item["item_id"] in known_ids:
        return "duplicate_item_id"
    if item.get("skill") not in SKILLS:
        return "invalid_skill"
    if not all(_text(item.get(k)) for k in ("question_type", "topic", "author")):
        return "missing_metadata"
    if _band_problem(item.get("target_band")):
        return "invalid_target_band"
    return None


def pending_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {json.loads(line)["item"]["item_id"]
            for line in path.read_text("utf-8").splitlines() if line.strip()}


def enqueue(path: Path, item: dict, submitted_by: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"status": PENDING, "submitted_by": submitted_by, "submitted_at": time.time(),
           "item": item}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
