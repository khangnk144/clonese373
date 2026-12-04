"""Paper manifest checks (stdlib only): which bank items make up each UC-09 mock paper.

`data/bank/mock_papers.json` lists, per paper, three Reading passages, four Listening scripts (one
per IELTS part, `null` = still to author), the Writing Task 1/2 items and one Speaking item.
`errors` are mistakes (unknown id, wrong part, item reused); `missing` is content still to author.
A paper can be published (status "ready") only with neither."""

import json
from pathlib import Path

from agent.question_groups import group_problems

MANIFEST_FILE = "mock_papers.json"
READING_PASSAGES, LISTENING_PARTS = 3, 4
READING_TOTAL = LISTENING_TOTAL = 40
READING_PER_PASSAGE = (8, 14)
LISTENING_PER_PART = 10


def load_banks(bank_dir: Path) -> dict[str, dict[str, dict]]:
    banks = {}
    for skill in ("reading", "listening", "writing", "speaking"):
        items = json.loads((bank_dir / f"{skill}.json").read_text(encoding="utf-8"))
        banks[skill] = {i["item_id"]: i for i in items}
    return banks


def load_manifest(bank_dir: Path) -> dict[int, dict]:
    data = json.loads((bank_dir / MANIFEST_FILE).read_text(encoding="utf-8"))
    return {p["number"]: p for p in data["papers"]}


def _item(banks, skill, item_id, errors):
    item = banks[skill].get(item_id)
    if item is None:
        errors.append(f"{skill}: unknown item id {item_id!r}")
    return item


def ids_of(paper: dict) -> list[str]:
    writing = paper.get("writing") or {}
    ids = [*paper.get("reading", []), *paper.get("listening", []),
           writing.get("task1"), writing.get("task2"), paper.get("speaking")]
    return [i for i in ids if i]


def paper_report(paper: dict, banks: dict) -> dict[str, list[str]]:
    errors: list[str] = []
    missing: list[str] = []
    reading = [i for i in paper.get("reading", []) if i]
    if len(reading) > READING_PASSAGES:
        errors.append(f"reading: {len(reading)} passages listed (max {READING_PASSAGES})")
    total = 0
    for rid in reading:
        item = _item(banks, "reading", rid, errors)
        if item:
            total += len(item["questions"])
            lo, hi = READING_PER_PASSAGE
            if not lo <= len(item["questions"]) <= hi:
                errors.append(f"{rid}: {len(item['questions'])} questions outside {lo}-{hi}")
            errors += [f"{rid}: {p}" for p in group_problems(item, "reading")]
    if len(reading) < READING_PASSAGES:
        missing.append(f"reading: {READING_PASSAGES - len(reading)} passage(s) to author")
    elif total != READING_TOTAL:
        missing.append(f"reading: {total} questions, needs {READING_TOTAL}")
    listening = list(paper.get("listening", []))
    if len(listening) != LISTENING_PARTS:
        errors.append(f"listening: needs a list of {LISTENING_PARTS} slots (use null for a gap)")
        listening = (listening + [None] * LISTENING_PARTS)[:LISTENING_PARTS]
    for part, sid in enumerate(listening, 1):
        if sid is None:
            missing.append(f"listening part {part}: script to author")
            continue
        item = _item(banks, "listening", sid, errors)
        if not item:
            continue
        if item.get("mock_listening_part") != part:
            errors.append(f"{sid}: mock_listening_part is {item.get('mock_listening_part')}, "
                          f"slot is part {part}")
        if len(item["questions"]) != LISTENING_PER_PART:
            missing.append(f"{sid}: {len(item['questions'])} questions, needs {LISTENING_PER_PART}")
        if not item.get("audio_url"):
            missing.append(f"{sid}: audio_url missing")
        errors += [f"{sid}: {p}" for p in group_problems(item, "listening")]
    writing = paper.get("writing") or {}
    for task in ("task1", "task2"):
        if not writing.get(task):
            missing.append(f"writing {task}: item to choose")
            continue
        item = _item(banks, "writing", writing[task], errors)
        if item and item.get("task_type") != task:
            errors.append(f"{writing[task]}: task_type is {item.get('task_type')!r}, slot is {task}")
    if not paper.get("speaking"):
        missing.append("speaking: item to choose")
    else:
        _item(banks, "speaking", paper["speaking"], errors)
    return {"errors": errors, "missing": missing}


def manifest_report(manifest: dict[int, dict], banks: dict) -> dict[int, dict[str, list[str]]]:
    """Per-paper reports; an item used by two papers (or twice in one) is an error for both."""
    reports = {n: paper_report(p, banks) for n, p in manifest.items()}
    owners: dict[str, list[int]] = {}
    for number, paper in manifest.items():
        for item_id in ids_of(paper):
            owners.setdefault(item_id, []).append(number)
    for item_id, numbers in owners.items():
        if len(numbers) > 1:
            for number in set(numbers):
                reports[number]["errors"].append(
                    f"{item_id}: used {len(numbers)} times across papers {sorted(set(numbers))}")
    for number, paper in manifest.items():
        if paper.get("status") not in ("ready", "draft"):
            reports[number]["errors"].append("status must be 'ready' or 'draft'")
    return reports
