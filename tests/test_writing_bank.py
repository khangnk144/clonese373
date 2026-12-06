import copy
import json

import pytest

from agent.writing.bank import (
    load_writing_bank,
    writing_bank_version,
    writing_get_item,
)
from agent.writing.bank_validation import validate_writing_bank


@pytest.fixture(scope="module")
def bank():
    return load_writing_bank(allow_drafts=True)


def item(bank, qtype):
    return copy.deepcopy(next(i for i in bank if i["question_type"] == qtype))


def draft(bank, qtype):
    pending = item(bank, qtype)
    pending["source"] = "llm_generated"
    pending["verification"] = {"status": "pending_human_review", "reviewer": None, "reviewed_at": None}
    return pending


def reject(items, message, *, drafts=True):
    with pytest.raises(ValueError, match=message):
        validate_writing_bank(items, allow_drafts=drafts)


def test_real_bank_validates(bank):
    assert len(bank) == 24
    assert {i["task_type"] for i in bank} == {"task1", "task2"}


def test_draft_gate_blocks_pending_items(bank):
    reject([draft(bank, "opinion")], "Draft bank disabled", drafts=False)
    assert validate_writing_bank([draft(bank, "opinion")], allow_drafts=True)


def test_pie_columns_must_sum_to_100(bank):
    broken = item(bank, "pie_chart")
    broken["charts"][0]["rows"][0][1] += 5
    reject([broken], "sum to 100")


def test_missing_or_unsupported_license_rejected(bank):
    broken = item(bank, "opinion")
    broken["license"] = "All-Rights-Reserved"
    reject([broken], "license")
    del broken["license"]
    reject([broken], "metadata keys")


def test_fake_verification_rejected(bank):
    fake = draft(bank, "opinion")
    fake["verification"]["reviewer"] = "Someone"
    reject([fake], "must not claim")
    approved_draft = draft(bank, "opinion")
    approved_draft["verification"]["status"] = "approved"
    reject([approved_draft], "must honestly retain")
    unapproved = draft(bank, "opinion")
    unapproved["source"] = "llm_generated_verified"
    reject([unapproved], "recorded human approval")


def test_structure_rules_rejected(bank):
    wrong_words = item(bank, "opinion")
    wrong_words["min_words"] = 150
    reject([wrong_words], "min_words")
    few_keywords = item(bank, "opinion")
    few_keywords["topic_keywords"] = few_keywords["topic_keywords"][:3]
    reject([few_keywords], "topic_keywords")
    same_charts = item(bank, "mixed_charts")
    same_charts["charts"][1]["chart_type"] = same_charts["charts"][0]["chart_type"]
    reject([same_charts], "different chart types")
    ragged = item(bank, "table")
    ragged["charts"][0]["rows"][0].pop()
    reject([ragged], "rectangular")
    text_cell = item(bank, "bar_chart")
    text_cell["charts"][0]["rows"][0][1] = "many"
    reject([text_cell], "numeric")
    half_step = item(bank, "line_graph")
    half_step["target_band"] = [4.3, 6]
    reject([half_step], "target band")


def test_duplicate_id_and_empty_rejected(bank):
    reject([bank[0], bank[0]], "Duplicate")
    reject([], "non-empty")


def test_get_item_and_version(bank, monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")
    first = bank[0]
    assert writing_get_item(first["item_id"]) == first
    version = writing_bank_version(first)
    assert version.startswith("writing-bank-v1:") and version == writing_bank_version(first)
    changed = {**first, "topic": first["topic"] + "!"}
    assert writing_bank_version(changed) != version
    with pytest.raises(ValueError, match="Không tìm thấy"):
        writing_get_item("does-not-exist")


def test_loader_reads_given_path(tmp_path, bank):
    path = tmp_path / "w.json"
    path.write_text(json.dumps(bank[:2]), encoding="utf-8")
    assert len(load_writing_bank(path, allow_drafts=True)) == 2


def test_wrong_chart_count_and_type_mismatch_rejected(bank):
    two = item(bank, "line_graph")
    two["charts"].append(copy.deepcopy(two["charts"][0]))
    reject([two], "requires 1 chart")
    one = item(bank, "mixed_charts")
    one["charts"].pop()
    reject([one], "requires 2 chart")
    mismatch = item(bank, "line_graph")
    mismatch["charts"][0]["chart_type"] = "bar"
    reject([mismatch], "does not match")


@pytest.mark.parametrize("field,value,message", [
    ("license", ["CC0-1.0"], "Unsupported question bank license"),
    ("license", None, "Unsupported question bank license"),
    ("source", ["llm_generated"], "Unknown bank provenance"),
    ("task_type", ["task1"], "Unknown Writing task_type"),
    ("question_type", {"a": 1}, "Unknown Writing question_type"),
])
def test_non_string_enum_fields_raise_value_error(bank, field, value, message):
    broken = item(bank, "opinion")
    broken[field] = value
    reject([broken], message)


def test_non_string_chart_type_raises_value_error(bank):
    broken = item(bank, "table")
    broken["charts"][0]["chart_type"] = ["table"]
    reject([broken], "Unknown chart type")
