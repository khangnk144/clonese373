import copy
import os

import numpy as np
import pytest

from agent.writing.bank import load_writing_bank
from agent.writing.checks import check_relevance
from agent.writing.relevance import keyword_coverage, keywords, reference_text
from evals import writing_essays as essays
from evals.writing_fixtures import HashedBagOfWordsEmbedder


@pytest.fixture(scope="module")
def bank():
    return {i["item_id"]: i for i in load_writing_bank(allow_drafts=True)}


def test_relevance_task2(bank):
    item = bank["wt2-university-peer-feedback"]
    embedder = HashedBagOfWordsEmbedder()
    on_topic = ("University students should use class time for peer feedback on written work "
                "because classmates can revise together, even if teachers have less time for "
                "new material.")
    off_topic = ("Volcanic eruptions in Iceland create dramatic landscapes and attract "
                 "geologists from many countries every single summer season.")
    assert not check_relevance(item, on_topic, embedder)["off_topic"]
    result = check_relevance(item, off_topic, embedder)
    assert result["off_topic"] and result["keyword_coverage"] == 0


def test_relevance_task1(bank):
    item = bank["wt1-da-nang-study-spaces"]
    embedder = HashedBagOfWordsEmbedder()
    on_topic = ("The line graph shows evening visits to the quiet reading area, the group "
                "study area and the computer area, with the computer area falling after 2023.")
    off_topic = "Yesterday we cooked noodles and walked along a sunny beach with friends."
    assert not check_relevance(item, on_topic, embedder)["off_topic"]
    assert check_relevance(item, off_topic, embedder)["off_topic"]


def test_keyword_coverage_requires_all_content_stems(bank):
    item = bank["wt1-da-nang-study-spaces"]  # labels: Quiet reading area / Group study area / ...
    assert keyword_coverage(item, "I grew up in a rural area far from the city.") == 0
    assert keyword_coverage(item, "The quiet reading area and the group study area, "
                                  "plus the computer area.") == 1
    assert keyword_coverage(item, "The quiet area only.") == 0  # 'reading' missing


def test_pie_keywords_use_row_labels_not_years(bank):
    item = bank["wt1-hoi-an-craft-materials"]
    assert keywords(item) == ["Clay", "Fabric", "Wood", "Recycled paper"]
    assert reference_text(item).endswith(": Clay, Fabric, Wood, Recycled paper")
    essay = "Spending on clay and fabric rose, while recycled paper and wood changed."
    assert keyword_coverage(item, essay) == 1
    assert keyword_coverage(item, "In 2022 and 2024 and 2026 things happened.") == 0


def test_offtopic_regressions_with_generic_words(bank):
    embedder = HashedBagOfWordsEmbedder()
    rural = ("Living in a rural area is peaceful because there is little traffic and neighbours "
             "know each other, although jobs are scarce and services are far away.")
    hours = ("Long working hours leave parents with no time for anything else, and they feel "
             "tired because there is never enough time to rest or see friends.")
    assert check_relevance(bank["wt1-da-nang-study-spaces"], rural, embedder)["off_topic"]
    assert check_relevance(bank["wt1-da-nang-family-activities"], hours, embedder)["off_topic"]


@pytest.mark.parametrize("headers", [
    ["2022/23", "2023/24", "2024/25"], ["2022-23", "2023-24"], ["Q1 2024", "Q2 2024"],
    ["2022–23", "2023–24"],
])
def test_period_style_headers_use_row_labels(bank, headers):
    item = copy.deepcopy(bank["wt1-hoi-an-craft-materials"])
    item["charts"][0]["columns"] = ["Material", *headers]
    assert keywords(item) == ["Clay", "Fabric", "Wood", "Recycled paper"]


def test_keywords_without_letters_are_dropped_from_coverage(bank):
    item = copy.deepcopy(bank["wt2-university-peer-feedback"])
    item["topic_keywords"] = ["2024", "peer feedback", "2025", "classmates"]
    # only the two letter-bearing keywords count: 1 of 2 covered
    assert keyword_coverage(item, "Peer feedback is useful.") == 0.5
    item["topic_keywords"] = ["2024", "2025"]
    assert keyword_coverage(item, "anything") == 0.0


class FixedSimilarity:
    """TEST ONLY: every chunk is a unit vector at a chosen cosine to the reference (last row)."""

    name, dim = "fixed", 2

    def __init__(self, cosine):
        self.cosine = cosine

    def embed_passages(self, texts):
        ref = [self.cosine, (1 - self.cosine**2) ** 0.5]
        return np.array([[1, 0]] * (len(texts) - 1) + [ref], dtype=np.float32)


@pytest.mark.parametrize("cosine,covered,expected", [
    (0.9, False, False),   # high similarity -> on topic whatever the coverage
    (0.9, True, False),
    (0.58, True, False),   # between floor and minimum: full coverage rescues
    (0.58, False, True),   # between floor and minimum, no coverage -> off topic
    (0.3, True, True),     # below the hard floor coverage cannot rescue
    (0.3, False, True),
])
def test_coverage_rescues_only_between_floor_and_minimum(bank, cosine, covered, expected):
    item = bank["wt2-university-peer-feedback"]
    essay = essays.NORMAL_T2 if covered else "Volcanoes erupt when pressure builds under rock."
    result = check_relevance(item, essay, FixedSimilarity(cosine))
    assert result["off_topic"] is expected
    assert (result["keyword_coverage"] == 1) is covered


@pytest.mark.skipif(os.getenv("RUN_EMBED_TESTS") != "1",
                    reason="set RUN_EMBED_TESTS=1 (downloads the model)")
def test_real_model_flags_generic_word_offtopic_essays(bank):
    from agent.writing.embedder import LocalEmbedder

    embedder = LocalEmbedder()
    rural = ("Living in a rural area is quiet and healthy. Farmers grow rice and vegetables, "
             "villagers know each other well and the air is clean, but there are fewer hospitals "
             "and schools than in the city, so many young people eventually leave.")
    hours = ("Long working hours are a serious problem today. Many employees have no time to "
             "rest, they come home exhausted, and managers expect them to answer emails at night, "
             "which harms health and productivity.")
    assert check_relevance(bank["wt1-da-nang-study-spaces"], rural, embedder)["off_topic"]
    assert check_relevance(bank["wt1-da-nang-family-activities"], hours, embedder)["off_topic"]
