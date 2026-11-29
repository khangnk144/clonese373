"""PlacementResult / SkillPlacement / ClusterRecord validators, both directions."""

import copy

import pytest
from pydantic import ValidationError

from agent.config import DISCLAIMER
from agent.placement.assemble import focus_basis, recommended_focus
from agent.placement.result_models import (
    ClusterRecord,
    PlacementResult,
    SkillEstimateDraft,
    SkillPlacement,
)


def skill(name, band=6.0, span=(5.5, 6.5), confidence="medium"):
    return {"skill": name, "band_estimate": band, "band_range": list(span) if band is not None
            else [0.0, 9.0], "confidence": confidence if band is not None else "low", "evidence": "x"}


def result(**changes):
    data = {"skills": [skill(s) for s in ("reading", "listening", "writing", "speaking")],
            "overall_estimate": 6.0, "items_answered": 26, "path": ["mid", "high", "mid"],
            "recommended_focus": ["writing"], "focus_basis": "comparison",
            "disclaimer": DISCLAIMER}
    data.update(changes)
    return data


def test_contract_example_shapes_round_trip():
    skills = [skill("reading", 6.5, (6.0, 7.0), "high"), skill("listening", 5.5, (5.0, 6.0)),
              skill("writing", 5.5, (5.0, 6.0)), skill("speaking", None)]
    model = PlacementResult.model_validate(result(skills=skills, overall_estimate=None))
    assert PlacementResult.model_validate(model.model_dump()) == model


@pytest.mark.parametrize("bad", [
    {"band_estimate": None, "band_range": [5.0, 6.0], "confidence": "low"},
    {"band_estimate": None, "band_range": [], "confidence": "low"},
    {"band_estimate": None, "band_range": [0.0, 9.0], "confidence": "medium"},
    {"band_estimate": 6.0, "band_range": [], "confidence": "low"},
    {"band_estimate": 6.0, "band_range": [6.5, 7.0], "confidence": "low"},
    {"band_estimate": 6.2, "band_range": [6.0, 7.0], "confidence": "low"},
    {"band_estimate": 9.5, "band_range": [9.0, 9.5], "confidence": "low"},
])
def test_skill_placement_rejects_inconsistent_bands(bad):
    with pytest.raises(ValidationError):
        SkillPlacement.model_validate({"skill": "writing", "evidence": "x", **bad})


def test_result_rejects_order_overall_focus_and_disclaimer_errors():
    good = result()
    PlacementResult.model_validate(good)
    swapped = copy.deepcopy(good)
    swapped["skills"][0], swapped["skills"][1] = swapped["skills"][1], swapped["skills"][0]
    cases = [swapped, result(overall_estimate=6.5), result(overall_estimate=None),
             result(recommended_focus=[]), result(recommended_focus=["writing", "writing"]),
             result(recommended_focus=["reading", "listening", "writing", "speaking"]),
             result(disclaimer="Official score"), result(path=["mid"] * 7),
             result(path=["expert"]), result(extra=1)]
    for case in cases:
        with pytest.raises(ValidationError):
            PlacementResult.model_validate(case)
    with_null = result(skills=good["skills"][:3] + [skill("speaking", None)])
    with pytest.raises(ValidationError):
        PlacementResult.model_validate(with_null)  # a null band forces overall null
    assert PlacementResult.model_validate({**with_null, "overall_estimate": None})


def test_focus_compares_only_skills_with_a_measured_band():
    skills = [skill("reading", 6.5), skill("listening", None), skill("writing", 5.0),
              skill("speaking", 5.5)]
    assert recommended_focus(skills) == ["writing", "speaking"]
    assert focus_basis(skills) == "comparison"


def test_a_single_measured_skill_is_not_a_comparison():
    """One band cannot show which skill is weaker: the list names the skills still to complete,
    never the skill that merely happened to be measured."""
    only_listening = [skill("reading", None), skill("listening", 7.0), skill("writing", None),
                      skill("speaking", None)]
    assert focus_basis(only_listening) == "insufficient_evidence"
    assert recommended_focus(only_listening) == ["reading", "writing", "speaking"]


def test_focus_without_any_band_lists_the_first_three_unmeasured_skills():
    """No band = no weakness evidence. The list means "complete these skills" and the schema caps
    it at 3, so with all four unmeasured it holds the first three."""
    skills = [skill(s, None) for s in ("reading", "listening", "writing", "speaking")]
    assert recommended_focus(skills) == ["reading", "listening", "writing"]
    assert focus_basis(skills) == "insufficient_evidence"


def test_focus_on_insufficient_evidence_lists_exactly_the_unmeasured_skills():
    skills = [skill("reading", None), skill("listening", None), skill("writing", 6.0),
              skill("speaking", None)]
    assert recommended_focus(skills) == ["reading", "listening", "speaking"]


def test_result_validator_checks_focus_against_the_bands():
    one = [skill("reading", 6.0)] + [skill(s, None) for s in ("listening", "writing", "speaking")]
    base = {"skills": one, "overall_estimate": None, "focus_basis": "insufficient_evidence"}
    assert PlacementResult.model_validate(
        result(**base, recommended_focus=["listening", "writing", "speaking"]))
    for bad in (["reading"], ["listening"], ["listening", "writing"],
                ["writing", "listening", "speaking"]):
        with pytest.raises(ValidationError):  # must equal the unmeasured skills, in test order
            PlacementResult.model_validate(result(**base, recommended_focus=bad))
    two = [skill("reading", 6.0), skill("listening", 5.0, (4.5, 5.5))] + [skill(s, None) for s in
                                                              ("writing", "speaking")]
    with pytest.raises(ValidationError):  # comparison may only focus a skill that has a band
        PlacementResult.model_validate(result(skills=two, overall_estimate=None,
                                              recommended_focus=["writing"]))
    assert PlacementResult.model_validate(result(skills=two, overall_estimate=None,
                                                 recommended_focus=["listening"]))


def test_result_rejects_a_focus_basis_that_does_not_match_the_bands():
    one = [skill("reading", 6.0)] + [skill(s, None) for s in ("listening", "writing", "speaking")]
    for bad in (result(focus_basis="insufficient_evidence"), result(focus_basis="guess"),
                result(skills=one, overall_estimate=None), {**result(), "focus_basis": None}):
        with pytest.raises(ValidationError):
            PlacementResult.model_validate(bad)
    assert PlacementResult.model_validate(result(
        skills=one, overall_estimate=None, focus_basis="insufficient_evidence",
        recommended_focus=["listening", "writing", "speaking"]))


def test_overall_uses_the_half_up_rule():
    bands = [6.5, 6.5, 5.5, 6.0]  # mean 6.125 -> 6.0
    skills = [skill(s, b, (b - 0.5, b + 0.5)) for s, b in
              zip(("reading", "listening", "writing", "speaking"), bands)]
    assert PlacementResult.model_validate(result(skills=skills, overall_estimate=6.0))
    with pytest.raises(ValidationError):
        PlacementResult.model_validate(result(skills=skills, overall_estimate=6.5))


def test_cluster_record_counts_and_stop_consistency():
    record = {"cluster_id": "reading-1", "skill": "reading", "cluster_index": 1,
              "item_ids": ["a", "b", "c", "d", "e"], "prior_difficulty": "mid", "correct": 4,
              "considered": 5, "skipped": 0, "accuracy": 0.8, "raw_decision": "up",
              "decision": "up", "next_difficulty": "high", "stop_reason": None,
              "rl_presented_total": 5, "timestamp": 1764050300.1}
    assert ClusterRecord.model_validate(record)
    for change in ({"correct": 6}, {"skipped": 1}, {"decision": "stop"},
                   {"stop_reason": "converged"}, {"rl_presented_total": 31}):
        with pytest.raises(ValidationError):
            ClusterRecord.model_validate({**record, **change})


def test_estimate_draft_is_strict():
    assert SkillEstimateDraft.model_validate({"band": 5.5, "evidence": "Đủ ý, ít lỗi.",
                                              "quote": "I agree"})
    for bad in ({"band": 5.2}, {"band": 10}, {"evidence": "ngắn"}, {"quote": "x"},
                {"overall": 9}):
        with pytest.raises(ValidationError):
            SkillEstimateDraft.model_validate({"band": 5.5, "evidence": "Đủ ý, ít lỗi.",
                                               "quote": "I agree", **bad})
