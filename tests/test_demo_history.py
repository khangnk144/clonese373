"""data/demo/history.json: schema, ids, band steps, review rules and the UC-10 story cases."""

import json
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

DATA = json.loads((Path(__file__).resolve().parent.parent / "data/demo/history.json")
                  .read_text(encoding="utf-8"))
RECORDS = DATA["records"]
CLASS_OF = {"l-minhanh": "dn-ielts-a", "l-quocbao": "dn-ielts-a", "l-thuytien": "dn-ielts-a",
            "l-ducthinh": "dn-ielts-b", "l-khanhlinh": "dn-ielts-b", "l-hoangnam": "dn-ielts-b"}
TEACHER_OF_CLASS = {"dn-ielts-a": "t-ha", "dn-ielts-b": "t-lan"}
SKILLS = {"listening", "reading", "writing", "speaking"}
UCS = {"uc01", "uc02", "uc03", "uc07", "uc09"}
TASKS = {"task1", "task2", "full", "part1", "part2", "part3", "section", None}
STATUSES = {"not_required", "pending", "approved", "adjusted", "rejected"}
REASONS = {"moderator_escalated", "jump_vs_previous", "integrity_flag", "low_confidence"}
INTEGRITY_FLAGS = {"off_topic", "possible_plagiarism", "injection_detected"}
WRITING_KEYS = {"task_response", "task_achievement", "coherence_cohesion", "lexical_resource",
                "grammatical_range_accuracy"}
SPEAKING_KEYS = {"fluency_coherence", "lexical_resource", "grammatical_range_accuracy",
                 "pronunciation"}
KINDS = {"vocab_review", "writing_practice", "speaking_practice", "reading_practice",
         "listening_practice"}


def round_half(x: float) -> float:
    return float((Decimal(str(x)) * 2).quantize(Decimal(1), rounding=ROUND_HALF_UP) / 2)


def is_band(x) -> bool:
    return isinstance(x, (int, float)) and 0 <= x <= 9 and x * 2 == int(x * 2)


def visible(r):
    return {"adjusted": r["teacher_band"], "approved": r["ai_band"],
            "not_required": r["ai_band"]}.get(r["review_status"])


def by_learner():
    out = defaultdict(list)
    for r in RECORDS:
        out[r["learner_id"]].append(r)
    return out


def test_top_level_and_ids():
    assert DATA["simulated"] is True and DATA["note"]
    assert set(DATA["weekly_targets"]) == set(CLASS_OF) == set(by_learner())
    ids = [r["record_id"] for r in RECORDS]
    assert len(ids) == len(set(ids)) and all(i.startswith("seed-") for i in ids)
    for a in DATA["activities"]:
        assert a["learner_id"] in CLASS_OF and a["kind"] in KINDS
        assert isinstance(a["count"], int) and a["count"] > 0 and -41 <= a["day_offset"] <= 0
    for targets in DATA["weekly_targets"].values():
        assert set(targets) == {"writing", "speaking", "reading", "listening", "vocab_reviews"}


@pytest.mark.parametrize("learner, records", by_learner().items())
def test_volume_and_coverage(learner, records):
    assert 15 <= len(records) <= 30
    assert {r["skill"] for r in records} == SKILLS
    assert {a["kind"] for a in DATA["activities"] if a["learner_id"] == learner} >= {"vocab_review"}
    days = [r["day_offset"] for r in records]
    assert min(days) <= -38 and max(days) >= -10  # about six weeks of history


def test_record_schema_and_band_steps():
    for r in RECORDS:
        assert r["skill"] in SKILLS and r["uc"] in UCS and r["task"] in TASKS
        assert isinstance(r["day_offset"], int) and -41 <= r["day_offset"] <= 0
        assert is_band(r["ai_band"]) and r["confidence"] in {"low", "medium", "high"}
        assert isinstance(r["flags"], list) and isinstance(r["weaknesses"], list)
        assert r["review_status"] in STATUSES and r["review_reason"] in REASONS | {None}
        if r["skill"] == "writing":
            assert r["task"] in {"task1", "task2"} and r["uc"] in {"uc02", "uc07"}
            keys = set(r["criteria"])
            assert keys == (WRITING_KEYS - {"task_achievement" if r["task"] == "task2"
                                            else "task_response"})
            assert all(is_band(v) for v in r["criteria"].values())
        elif r["skill"] == "speaking":
            assert r["uc"] == "uc03" and set(r["criteria"]) == SPEAKING_KEYS
            assert r["criteria"]["pronunciation"] is None
            assert all(is_band(v) for k, v in r["criteria"].items() if k != "pronunciation")
        else:
            assert r["criteria"] is None and r["uc"] in {"uc01", "uc09"}


def test_overall_matches_criteria_by_ielts_rounding():
    for r in RECORDS:
        if r["skill"] in {"writing", "speaking"}:
            scores = [v for v in r["criteria"].values() if v is not None]
            assert len(scores) == (4 if r["skill"] == "writing" else 3)
            assert r["ai_band"] == round_half(sum(scores) / len(scores)), r["record_id"]


def test_weaknesses_exist_in_the_catalog():
    catalog = DATA["weakness_catalog"]
    assert all(isinstance(v, str) and v for v in catalog.values())
    generic = {"writing.grammar", "writing.lexis", "writing.cohesion", "writing.task",
               "speaking.fluency", "speaking.lexis", "speaking.grammar", "reading.multiple_choice",
               "reading.true_false_not_given", "reading.short_answer", "listening.multiple_choice",
               "listening.short_answer", "writing.articles", "writing.tenses", "writing.plural_s",
               "writing.collocation", "reading.tfng_not_given", "listening.spelling",
               "speaking.short_part1"}
    assert generic <= set(catalog)
    for r in RECORDS:
        assert set(r["weaknesses"]) <= set(catalog), r["record_id"]
        assert all(w.startswith(r["skill"] + ".") for w in r["weaknesses"])


def test_review_status_rules():
    for r in RECORDS:
        teacher = TEACHER_OF_CLASS[CLASS_OF[r["learner_id"]]]
        status = r["review_status"]
        if r["skill"] in {"reading", "listening"}:
            assert status == "not_required"
        if status == "not_required":
            assert r["review_reason"] is None and r["teacher_band"] is None
            assert r["reviewed_by"] is None and r["review_day_offset"] is None
            assert r["teacher_note"] is None
        else:
            assert r["skill"] in {"writing", "speaking"} and r["review_reason"] is not None
        if status == "pending":
            assert r["reviewed_by"] is None and r["review_day_offset"] is None
            assert r["teacher_band"] is None
        if status in {"approved", "adjusted", "rejected"}:
            assert r["reviewed_by"] == teacher, r["record_id"]  # teaches the learner's class
            assert r["day_offset"] < r["review_day_offset"] <= 0 and r["teacher_note"]
        if status == "adjusted":
            assert is_band(r["teacher_band"]) and r["teacher_band"] != r["ai_band"]
        else:
            assert r["teacher_band"] is None


def test_not_required_records_agree_with_the_needs_review_rules():
    """No seeded record skips review although the UC-10 rules would have flagged it."""
    for records in by_learner().values():
        previous = {}
        for r in sorted(records, key=lambda x: x["day_offset"]):
            if r["skill"] in {"writing", "speaking"} and r["review_status"] == "not_required":
                assert r["confidence"] != "low" and not set(r["flags"]) & INTEGRITY_FLAGS
                prev = previous.get(r["skill"])
                assert prev is None or abs(r["ai_band"] - prev) < 1.0, r["record_id"]
            if visible(r) is not None:
                previous[r["skill"]] = visible(r)


def test_pending_cases_for_uc10():
    pending = [(r["learner_id"], r["skill"], r["review_reason"])
               for r in RECORDS if r["review_status"] == "pending"]
    assert sorted(pending) == sorted([
        ("l-thuytien", "speaking", "jump_vs_previous"),
        ("l-ducthinh", "writing", "low_confidence"),
        ("l-khanhlinh", "writing", "moderator_escalated")])
    jump = next(r for r in RECORDS if r["learner_id"] == "l-thuytien"
                and r["review_status"] == "pending")
    earlier = [visible(r) for r in by_learner()["l-thuytien"]
               if r["skill"] == "speaking" and r["day_offset"] < jump["day_offset"]]
    assert jump["ai_band"] - earlier[-1] >= 1.5


def test_historical_reviews_cover_every_decision_and_both_teachers():
    reviewed = [r for r in RECORDS if r["review_status"] in {"approved", "adjusted", "rejected"}]
    assert {r["review_status"] for r in reviewed} == {"approved", "adjusted", "rejected"}
    assert {r["reviewed_by"] for r in reviewed} == {"t-ha", "t-lan"}


def series(learner, skill):
    return [r for r in sorted(by_learner()[learner], key=lambda x: x["day_offset"])
            if r["skill"] == skill and visible(r) is not None]


def test_story_minhanh_improves_with_recurring_articles_weakness():
    writing = series("l-minhanh", "writing")
    assert writing[0]["ai_band"] == 5.0 and writing[-1]["ai_band"] == 6.0
    assert sum("writing.articles" in r["weaknesses"] for r in writing) >= 5


def test_story_quocbao_is_steady():
    bands = [visible(r) for s in SKILLS for r in series("l-quocbao", s)]
    assert min(bands) >= 6.0 and max(bands) <= 6.5


def test_story_thuytien_is_skewed():
    def mean(skill):
        rows = series("l-thuytien", skill)
        return sum(r["ai_band"] for r in rows) / len(rows)

    assert 6.9 <= mean("reading") <= 7.4 and 4.9 <= mean("writing") <= 5.2


def test_story_ducthinh_and_khanhlinh_levels():
    for learner, lo, hi in (("l-ducthinh", 4.0, 5.0), ("l-khanhlinh", 6.5, 7.5)):
        bands = [r["ai_band"] for r in by_learner()[learner]]
        assert lo <= sum(bands) / len(bands) <= hi and lo <= min(bands) and max(bands) <= hi + 0.5


def test_hoangnam_has_history_but_an_empty_last_week():
    records = by_learner()["l-hoangnam"]
    assert len(records) >= 15
    assert all(r["day_offset"] < -6 for r in records)
    assert all(a["day_offset"] < -6 for a in DATA["activities"] if a["learner_id"] == "l-hoangnam")
    others = Counter(r["learner_id"] for r in RECORDS if r["day_offset"] >= -6)
    assert all(others[learner] >= 2 for learner in CLASS_OF if learner != "l-hoangnam")
