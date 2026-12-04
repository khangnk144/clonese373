"""Assignment rules for the real bank (2.1 / 1.5.1), enforced by scripts/validate_bank.py."""

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "validate_bank", ROOT / "scripts" / "validate_bank.py")
vb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vb)


def test_real_bank_has_no_rule_violations():
    report = vb.validate()
    problems = [f"{i['item_id']}: {e}" for i in report["items"] for e in i["errors"]]
    assert problems + report["bank"] == []


def test_real_bank_meets_minimum_counts():
    counts = vb.validate()["counts"]
    assert counts["reading"] >= 6 and counts["listening"] >= 4
    assert counts["writing_task1"] >= 10 and counts["writing_task2"] >= 10
    assert counts["speaking"] >= 10


def test_body_word_rule_ignores_title_and_paragraph_labels():
    passage = "A TITLE OF THE TEXT\n\nA\none two three\n\nB\nfour — five"
    assert vb.reading_body_words(passage) == 5  # "—" alone is not a word
    assert vb.listening_body_words("GUIDE: hello there\n\nMR LEE: ok") == 3


def test_span_and_answer_matching():
    text = "The Nile’s flood left silt. It was thirty-five dollars. H, A, R, T."
    assert vb.span_in_text("the Nile's flood... thirty-five dollars", text)
    assert not vb.span_in_text("the Nile's flood... forty dollars", text)
    assert vb.answer_in_text("$35", text) and vb.answer_in_text("Hart", text)
    assert not vb.answer_in_text("silver", text)


def _question(**over):
    q = {"question_id": "q", "question_type": "short_answer", "word_limit": 1,
         "answer_key": "silt", "evidence_span": "left silt"}
    return {**q, **over}


@pytest.mark.parametrize("question, fragment", [
    (_question(answer_key="silver"), "not found verbatim"),
    (_question(answer_key="flood silt"), "exceeds word_limit"),
    (_question(evidence_span="never said"), "evidence_span not found"),
    (_question(answer_key=""), "answer_key missing"),
    (_question(question_type="multiple_choice", options=["A", "B", "C", "D"], answer_key="E"),
     "not in options"),
    (_question(question_type="true_false_not_given", options=vb.TFNG, answer_key="Not Given",
               evidence_span="left silt"), "NOT GIVEN"),
])
def test_question_rules_detect_violations(question, fragment):
    errors: list[str] = []
    vb.check_question(question, "The flood left silt.", errors, [], "passage")
    assert any(fragment in e for e in errors), errors


def test_item_without_provenance_is_rejected():
    errors: list[str] = []
    vb.check_meta({"item_id": "x", "skill": "reading", "source": "Provided Text",
                   "license": "CC BY-SA 3.0"}, errors, [])
    text = " ".join(errors)
    assert "source" in text and "license" in text and "missing metadata" in text


def test_open_license_needs_url_and_attribution():
    item = {k: "x" for k in vb.META} | {"target_band": [5, 6], "source": "open_license",
                                          "license": "CC-BY-SA-4.0"}
    errors: list[str] = []
    vb.check_meta(item, errors, [])
    assert "source_url" in " ".join(errors) and "attribution" in " ".join(errors)


def test_validator_flags_a_broken_copy_of_the_bank(tmp_path):
    for name in ("reading", "listening", "writing", "speaking", "mock_papers"):
        shutil.copy(ROOT / "data" / "bank" / f"{name}.json", tmp_path / f"{name}.json")
    path = tmp_path / "reading.json"
    items = json.loads(path.read_text(encoding="utf-8"))
    items[0]["questions"][0]["answer_key"] = "not an option"
    path.write_text(json.dumps(items), encoding="utf-8")
    assert vb.violations(vb.validate(tmp_path)) >= 1
