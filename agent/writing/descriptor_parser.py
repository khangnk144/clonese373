"""Parse the official Writing band-descriptor PDF tables into criterion x band chunks."""

from agent.writing.retrieval import CRITERIA

SOURCE = "https://web.archive.org/web/20261026111044id_/https://ielts.org/cdn/ielts-guides/ielts-writing-band-descriptors.pdf"
# 1-based PDF pages holding each task's descriptor tables.
TASK_PAGES = {"writing_task1": range(3, 6), "writing_task2": range(7, 10)}
BANDS = range(1, 10)
# Lowercase phrase each header cell must contain, in column order after "Band Score".
HEADER_KEYS = {
    "writing_task1": ("task achievement", "coherence", "lexical", "grammatical"),
    "writing_task2": ("task response", "coherence", "lexical", "grammatical"),
}


def _clean(cell) -> str:
    return " ".join((cell or "").split())


def table_chunks(rows, test_part: str, page: int, digest: str) -> list[dict]:
    """Chunks of one extracted table. The header row must map to the expected criterion order."""
    short = test_part.removeprefix("writing_")
    header_ok, chunks = False, []
    for row in rows:
        label = _clean(row[0]) if row else ""
        if len(row) >= 5 and label.lower().startswith("band"):
            cells = [_clean(c).lower().replace("&", "and") for c in row[1:5]]
            if not all(key in cell for key, cell in zip(HEADER_KEYS[test_part], cells, strict=True)):
                raise RuntimeError(
                    f"Header bảng trang {page} không khớp thứ tự tiêu chí {test_part}: {cells}."
                )
            header_ok = True
            continue
        if len(row) < 5 or not label.isdigit() or int(label) not in BANDS:
            continue
        if not header_ok:
            raise RuntimeError(f"Bảng trang {page} có dòng band trước header, không xác minh được.")
        for criterion, text in zip(CRITERIA[test_part], row[1:5], strict=True):
            text = _clean(text)
            if len(text) < 10:
                continue
            chunks.append({
                "chunk_id": f"writing:{short}:{criterion}:{int(label)}:{digest[:8]}",
                "test_part": test_part, "criterion": criterion, "band": int(label),
                "version": digest[:12], "source_url": SOURCE, "page": page, "text": text,
            })
    return chunks


def parse_pdf(data: bytes, digest: str) -> list[dict]:
    import pymupdf

    chunks = []
    with pymupdf.open(stream=data, filetype="pdf") as document:
        for test_part, pages in TASK_PAGES.items():
            for page in pages:
                for table in document[page - 1].find_tables().tables:
                    chunks += table_chunks(table.extract(), test_part, page, digest)
    return chunks


def check_complete(chunks: list[dict]) -> None:
    expected = {(t, c, b) for t, cs in CRITERIA.items() for c in cs for b in BANDS}
    found = {(c["test_part"], c["criterion"], c["band"]) for c in chunks}
    if found != expected or len(chunks) != len({c["chunk_id"] for c in chunks}):
        raise RuntimeError(
            f"Official PDF layout changed; missing={sorted(expected - found)}, "
            f"unexpected={sorted(found - expected)}. Inspect the source and update the "
            "parser, do not use partial descriptors."
        )
