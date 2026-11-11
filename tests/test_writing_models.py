import copy

import pytest
from pydantic import ValidationError

from agent.writing.checks import compute_writing_band
from agent.writing.models import WritingAssessment, WritingDraft
from evals import writing_essays as essays
from evals.writing_fixtures import make_writing_service, sample_draft


@pytest.fixture(autouse=True)
def draft_bank(monkeypatch):
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "1")


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    """A saved, valid Task 2 result to mutate."""
    service, _ = make_writing_service(tmp_path_factory.mktemp("good"))
    return service.assess(essays.T2_ITEM, essays.NORMAL_T2).assessment


def mutated(good, change):
    data = copy.deepcopy(good)
    change(data)
    return data


def test_valid_result_round_trips(good):
    assert WritingAssessment.model_validate(good).model_dump() == good


@pytest.mark.parametrize("change,message", [
    (lambda d: d["criteria"][0]["evidence"][0].update(start_char=1, end_char=9), "Vị trí trích dẫn"),
    (lambda d: d["criteria"][1].update(
        descriptor_refs=["writing:task1:coherence_cohesion:5:testonly"]), "descriptor_ref"),
    (lambda d: d["criteria"][1].update(
        descriptor_refs=["writing:task2:lexical_resource:5:testonly"]), "descriptor_ref"),
    (lambda d: d["criteria"][1].update(descriptor_refs=["writing:fake:9"]), "descriptor_ref"),
    (lambda d: d.update(overall_band=7.0), "overall_band"),
    (lambda d: d["criteria"][0].update(criterion="task_achievement"), "Bộ tiêu chí"),
    (lambda d: d["criteria"].pop(), "at least 4"),
    (lambda d: d.update(flags=["under_length"]), "under_length"),
    (lambda d: d.update(flags=["off_topic"]), "off_topic"),
    (lambda d: d.update(flags=["possible_plagiarism"]), "possible_plagiarism"),
    (lambda d: d.update(flags=["injection_detected", "injection_detected"]), "trùng"),
    (lambda d: d.update(flags=["bad_flag"]), "Input should be"),
    (lambda d: d.update(word_count=3), "word_count"),
    (lambda d: d["corrections"][0].update(original="not in the essay at all"), "nguyên văn"),
    (lambda d: d.update(disclaimer="Official score"), "Input should be"),
    (lambda d: d.update(surprise=1), "Extra inputs"),
    (lambda d: d["criteria"][0].update(band=6.5), "valid integer"),
])
def test_final_validators_reject(good, change, message):
    with pytest.raises(ValidationError, match=message):
        WritingAssessment.model_validate(mutated(good, change))


def test_offtopic_result_with_high_task_response_rejected(good):
    def change(data):
        data["relevance"].update(code_off_topic=True, off_topic_level="suspected", off_topic=True)
        data["flags"] = ["off_topic"]
    with pytest.raises(ValidationError, match="vượt giới hạn band"):
        WritingAssessment.model_validate(mutated(good, change))


def confirmed(data, **bands):
    data["relevance"].update(code_off_topic=True, model_task_relevance="off_topic",
                             off_topic_level="confirmed", off_topic=True)
    data["flags"] = ["off_topic"]
    for criterion in data["criteria"]:
        criterion["band"] = bands.get(criterion["criterion"], 2)
    data["overall_band"] = compute_writing_band([c["band"] for c in data["criteria"]])


def test_confirmed_off_topic_caps_each_criterion_by_descriptor(good):
    ok = {"task_response": 2, "coherence_cohesion": 2, "lexical_resource": 4,
          "grammatical_range_accuracy": 9}
    WritingAssessment.model_validate(mutated(good, lambda d: confirmed(d, **ok)))
    for name, band in (("task_response", 3), ("coherence_cohesion", 3), ("lexical_resource", 5)):
        with pytest.raises(ValidationError, match="vượt giới hạn band"):
            WritingAssessment.model_validate(mutated(good, lambda d: confirmed(d, **{**ok, name: band})))


@pytest.mark.parametrize("fields", [
    {"off_topic_level": "none"},  # code says off-topic but the level says none
    {"off_topic_level": "confirmed"},  # only the code signal is set
    {"off_topic": False},  # level suspected but the boolean disagrees
])
def test_relevance_level_must_match_the_two_signals(good, fields):
    def change(data):
        data["relevance"].update(code_off_topic=True, off_topic_level="suspected", off_topic=True)
        data["relevance"].update(fields)
    with pytest.raises(ValidationError, match="Mức lạc đề"):
        WritingAssessment.model_validate(mutated(good, change))


@pytest.mark.parametrize("change", [
    lambda d: d["criteria"][0].update(band=6.5),
    lambda d: d["criteria"][0].update(band=True),
    lambda d: d["criteria"][0].update(band=0),
    lambda d: d["criteria"][0].update(band=10),
    lambda d: d["criteria"].pop(),
    lambda d: d["criteria"][0]["evidence"][0].update(quote="ab"),
    lambda d: d["criteria"][0].update(evidence=[]),
    lambda d: d["corrections"].clear(),
    lambda d: d.update(task_relevance="maybe"),
    lambda d: d.update(overall_band=7),
])
def test_draft_schema_rejects(change):
    WritingDraft.model_validate(sample_draft())
    data = sample_draft()
    change(data)
    with pytest.raises(ValidationError):
        WritingDraft.model_validate(data)


def test_descriptor_refs_allow_four_cited_plus_one_cap_chunk_but_not_six(good):
    name = good["criteria"][0]["criterion"]
    refs = [f"writing:task2:{name}:{b}:x" for b in range(1, 7)]
    WritingAssessment.model_validate(mutated(good, lambda d: d["criteria"][0].update(
        descriptor_refs=refs[:5])))
    with pytest.raises(ValidationError, match="at most 5"):
        WritingAssessment.model_validate(mutated(good, lambda d: d["criteria"][0].update(
            descriptor_refs=refs)))
