import json
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pytest

from agent.writing.checks import (
    check_plagiarism,
    compute_writing_band,
    count_words,
)
from agent.writing.plagiarism import load_corpus

SAMPLE = (
    "Some people believe that universities should spend more class time on peer feedback "
    "because students learn a great deal from reading and improving the written work of "
    "their classmates, although teachers also need time to introduce new material."
)
CORPUS = [{"doc_id": "s1", "task_type": "task2", "source_url": "TEST_ONLY",
           "license": "TEST_ONLY", "text": SAMPLE}]


@pytest.mark.parametrize("text,expected", [
    ("", 0), ("   \n\t ", 0), ("one two  three", 3), ("a - b — c", 3), ("... !!! ???", 0),
    ("well-known 2024 e.g. don't", 4), ("line1\nline2\r\nline3", 3),
])
def test_count_words(text, expected):
    assert count_words(text) == expected


@pytest.mark.parametrize("bands,expected", [
    ([6, 6, 6, 6], 6.0), ([6, 6, 6, 7], 6.5), ([6, 6, 7, 7], 6.5), ([6.5, 6.5, 6.5, 7], 6.5),
    ([6, 7, 7, 7], 7.0), ([5, 5, 5.5, 5.5], 5.5), ([0, 0, 0, 0], 0.0), ([9, 9, 9, 9], 9.0),
    ([6, 6, 6, 6.5], 6.0),  # mean 6.125 -> nearest half is 6.0
    ([6, 6.5, 6.5, 6.5], 6.5),  # mean 6.375 -> 6.5
    ([5.5, 6, 6, 6], 6.0),  # mean 5.875 -> 6.0
])
def test_compute_writing_band(bands, expected):
    assert compute_writing_band(bands) == expected


def test_half_way_means_round_up():
    # mean 6.25 sits exactly between 6.0 and 6.5 -> rounds half-up to 6.5
    assert compute_writing_band([6, 6, 6.5, 6.5]) == 6.5
    # mean 6.75 sits exactly between 6.5 and 7.0 -> 7.0
    assert compute_writing_band([6.5, 6.5, 7, 7]) == 7.0


@pytest.mark.parametrize("bands", [[6, 6, 6], [6] * 5, [6, 6, 6, 6.3], [6, 6, 6, 10],
                                   [6, 6, 6, -1], [6, 6, 6, "7"], [6, 6, 6, True],
                                   [6, 6, 6, Fraction(13, 2)], [6, 6, 6, Decimal("6.5")],
                                   [6, 6, 6, float("nan")]])
def test_compute_writing_band_rejects_bad_input(bands):
    with pytest.raises(ValueError):
        compute_writing_band(bands)


def test_plagiarism_near_copy_flagged_with_correct_spans():
    essay = "In my view, " + SAMPLE.replace("a great deal", "a lot")
    result = check_plagiarism(essay, CORPUS)
    assert result["flagged"] and result["score"] >= 0.5
    match = result["matches"][0]
    assert match["doc_id"] == "s1"
    assert match["spans"]
    for span in match["spans"]:
        assert 0 <= span["start_char"] < span["end_char"] <= len(essay)
    covered = essay[match["spans"][0]["start_char"]:match["spans"][0]["end_char"]]
    assert covered.startswith("Some people believe")
    assert "In my view" not in covered


def test_plagiarism_exact_span_offsets():
    doc = [{**CORPUS[0], "text": "alpha beta gamma delta epsilon zeta"}]
    essay = "Intro words. Alpha, beta gamma-delta epsilon!"
    result = check_plagiarism(essay, doc, n=5, threshold=0.1)
    (span,) = result["matches"][0]["spans"]
    assert essay[span["start_char"]:span["end_char"]] == "Alpha, beta gamma-delta epsilon"
    assert result["score"] == pytest.approx(1 / 3)  # 1 of 3 distinct essay 5-grams


def test_plagiarism_unrelated_and_edge_cases_not_flagged():
    own = ("I think that technology changes how young people learn at school, since "
           "tablets and online tools give quick access to information and exercises.")
    assert not check_plagiarism(own, CORPUS)["flagged"]
    assert check_plagiarism("too short", CORPUS)["score"] == 0.0
    empty = check_plagiarism(SAMPLE, [])
    assert empty["score"] == 0.0 and not empty["flagged"] and empty["corpus_size"] == 0


def test_load_corpus_missing_and_valid(tmp_path):
    assert load_corpus(tmp_path / "nope.json") == ([], False)
    path = tmp_path / "c.json"
    path.write_text(json.dumps(CORPUS), encoding="utf-8")
    assert load_corpus(path) == (CORPUS, True)
    path.write_text('[{"doc_id": "x"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="sai định dạng"):
        load_corpus(path)
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError, match="Không đọc được"):
        load_corpus(path)


def test_plagiarism_offsets_survive_length_changing_lowercase():
    doc = [{**CORPUS[0], "text": "alpha beta gamma delta epsilon"}]
    essay = "İİ alpha beta gamma delta epsilon"
    (span,) = check_plagiarism(essay, doc, n=5, threshold=0.1)["matches"][0]["spans"]
    assert essay[span["start_char"]:span["end_char"]] == "alpha beta gamma delta epsilon"


def test_plagiarism_rejects_bad_n():
    with pytest.raises(ValueError):
        check_plagiarism(SAMPLE, CORPUS, n=0)


@pytest.mark.parametrize("docs", [
    [CORPUS[0], CORPUS[0]],  # duplicate doc_id
    [{**CORPUS[0], "task_type": "task3"}],
    [{**CORPUS[0], "license": ""}],
    [{**CORPUS[0], "license": None}],
    [{**CORPUS[0], "task_type": ["task1"]}],
    [{**CORPUS[0], "doc_id": ["x"]}],
    [{**CORPUS[0], "source_url": 5}],
])
def test_load_corpus_rejects_invalid_documents(tmp_path, docs):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(docs), encoding="utf-8")
    with pytest.raises(ValueError, match="sai định dạng"):
        load_corpus(path)


def test_numpy_numbers_accepted_as_bands():
    assert compute_writing_band([np.float32(6.5)] * 4) == 6.5
    assert compute_writing_band([np.int64(6)] * 4) == 6.0
    assert compute_writing_band([np.float64(6), 7, 7, 7]) == 7.0
