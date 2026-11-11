import pytest

from agent.writing.descriptor_parser import check_complete, table_chunks
from agent.writing.retrieval import CRITERIA

TASK1_HEADER = ["Band Score", "Task Achievement", "Coherence and Cohesion",
                "Lexical Resource", "Grammatical Range and Accuracy"]
TASK2_HEADER = ["Band\nScore", "Task Response", "Coherence & Cohesion",
                "Lexical Resource", "Grammatical Range & Accuracy"]


def band_row(band):
    return [str(band)] + [f"cell text for band {band} column {i}" for i in range(4)]


def test_table_chunks_maps_columns_to_criteria():
    chunks = table_chunks([TASK1_HEADER, band_row(9), band_row(8)], "writing_task1", 3, "ab" * 32)
    assert len(chunks) == 8
    first = chunks[0]
    assert first["criterion"] == "task_achievement" and first["band"] == 9
    assert first["chunk_id"] == "writing:task1:task_achievement:9:abababab"
    assert [c["criterion"] for c in chunks[:4]] == list(CRITERIA["writing_task1"])


def test_task2_header_with_ampersand_and_newline_accepted():
    chunks = table_chunks([TASK2_HEADER, band_row(5)], "writing_task2", 8, "cd" * 32)
    assert chunks[0]["criterion"] == "task_response"


def test_swapped_header_columns_fail_loudly():
    swapped = ["Band Score", "Lexical Resource", "Task Achievement",
               "Coherence and Cohesion", "Grammatical Range and Accuracy"]
    with pytest.raises(RuntimeError, match="không khớp"):
        table_chunks([swapped, band_row(5)], "writing_task1", 3, "ab" * 32)


def test_task1_header_on_task2_pages_fails():
    with pytest.raises(RuntimeError, match="không khớp"):
        table_chunks([TASK1_HEADER, band_row(5)], "writing_task2", 7, "ab" * 32)


def test_band_row_before_header_fails():
    with pytest.raises(RuntimeError, match="trước header"):
        table_chunks([band_row(5)], "writing_task1", 3, "ab" * 32)


def test_short_cells_and_unrelated_rows_skipped():
    rows = [TASK1_HEADER, ["0", "x", "y", "z", "w"], ["note", "a", "b", "c", "d"],
            ["7", "", "short", band_row(7)[3], band_row(7)[4]]]
    chunks = table_chunks(rows, "writing_task1", 3, "ab" * 32)
    assert [c["criterion"] for c in chunks] == ["lexical_resource", "grammatical_range_accuracy"]


def full_chunks():
    return [{"chunk_id": f"{t}:{c}:{b}", "test_part": t, "criterion": c, "band": b}
            for t, cs in CRITERIA.items() for c in cs for b in range(1, 10)]


def test_check_complete_accepts_full_and_rejects_missing_or_duplicate():
    chunks = full_chunks()
    check_complete(chunks)
    with pytest.raises(RuntimeError, match="layout changed"):
        check_complete(chunks[1:])
    with pytest.raises(RuntimeError, match="layout changed"):
        check_complete(chunks + [chunks[0]])
