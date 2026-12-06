import unicodedata

import pytest
from test_writing_agent import prepared_tools

from agent.writing.essay_input import validate_essay
from agent.writing.models import WritingDraft
from agent.writing.quote_align import align_quote

NFC = "Café résumé is naïve and très bon."
NFD = unicodedata.normalize("NFD", NFC)


def test_typography_folding_still_maps_to_the_essay_span():
    nbsp, ligature = chr(0xA0), chr(0xFB01)
    essay = f"It’s a “nice”{nbsp}result – really {ligature}ne."
    assert align_quote("It's a \"nice\" result - really fine", essay) == essay[:-1]
    assert align_quote('"nice" result', essay) == "“nice”" + nbsp + "result"


def test_nfd_essay_is_stored_as_nfc_and_matches_an_nfc_quote():
    assert NFD != NFC
    stored = validate_essay(NFD)
    assert stored == NFC
    assert align_quote("résumé is naïve", stored) == "résumé is naïve"


def test_nfd_quote_is_aligned_to_the_nfc_essay():
    quote = unicodedata.normalize("NFD", "résumé is naïve")
    assert quote not in NFC
    assert align_quote(quote, NFC) == "résumé is naïve"


def test_match_may_not_start_or_end_inside_a_multi_char_expansion():
    essay = "Only ½ of students agreed; 3½ is odd."  # NFKC: "1⁄2"
    assert align_quote("2 of students agreed", essay) is None
    assert align_quote("Only 1", essay) is None
    assert align_quote("Only 1⁄2 of students", essay) == "Only ½ of students"


def test_validate_draft_rejects_an_aligned_span_over_the_model_length_limits(tmp_path):
    tools, data = prepared_tools(tmp_path)
    ligatures = chr(0xFB03)  # folds to "ffi": the essay span is 3x longer than the quote
    essay = "ffi" * 300 + " abc"
    data["criteria"][0]["evidence"] = [{"quote": ligatures * 300}]
    with pytest.raises(ValueError, match="too long"):
        tools.validate_draft(WritingDraft.model_validate(data), essay)
    data["criteria"][0]["evidence"] = [{"quote": "abc def"}]
    data["corrections"][0]["original"] = ligatures * 200
    with pytest.raises(ValueError, match="correction.original is too long"):
        tools.validate_draft(WritingDraft.model_validate(data), "ffi" * 200 + " abc def")


def test_case_difference_maps_to_the_essay_span_unless_ambiguous():
    essay = "For example, in my first year, I learned. Notes help."
    assert align_quote("In my first year", essay) == "in my first year"
    assert align_quote("notes help", essay) == "Notes help"
    assert align_quote("SAW it", "I saw it. You Saw it.") is None  # two case-folded matches
