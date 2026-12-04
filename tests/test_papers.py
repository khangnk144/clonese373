"""Validate data/bank/papers.json against the bank files.

Run from repo root:  python -m pytest tests/test_papers.py   (or: python tests/test_papers.py)
"""
import json
import random
import re
import shutil
from pathlib import Path

import pytest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data/bank").is_dir())
BANK = ROOT / "data/bank"
SKILLS = ("reading", "listening", "writing", "speaking")


def load(name):
    return json.loads((BANK / name).read_text(encoding="utf-8"))


def index(name):
    return {i["item_id"]: i for i in load(name)}


def paper_refs(p):
    return {
        "reading": p["reading"],
        "listening": p["listening"],
        "writing": [p["writing"]["task1"], p["writing"]["task2"]],
        "speaking": [p["speaking"]],
    }


def check():
    papers = load("papers.json")
    banks = {s: index(f"{s}.json") for s in ("reading", "listening", "writing", "speaking")}
    errors = []

    ids = [p["paper_id"] for p in papers]
    if len(ids) != len(set(ids)):
        errors.append("paper_id trùng")

    used = {}  # (skill, item_id) -> paper_id
    audio_used = {}  # tên file audio -> (paper_id, item_id)
    for p in papers:
        refs = paper_refs(p)
        if len(refs["reading"]) != 3:
            errors.append(f"{p['paper_id']}: cần đúng 3 passage Reading")
        if len(refs["listening"]) != 4:
            errors.append(f"{p['paper_id']}: cần đúng 4 recording Listening")
        for skill, item_ids in refs.items():
            if len(item_ids) != len(set(item_ids)):
                errors.append(f"{p['paper_id']}: {skill} có mục lặp")
            for iid in item_ids:
                item = banks[skill].get(iid)
                if item is None:
                    errors.append(f"{p['paper_id']}: {skill} '{iid}' không có trong bank")
                    continue
                if item.get("pool") != "mock":
                    errors.append(f"{p['paper_id']}: {iid} thuộc pool '{item.get('pool')}', không phải 'mock'")
                key = (skill, iid)
                if key in used and used[key] != p["paper_id"]:
                    errors.append(f"{iid} dùng chung giữa {used[key]} và {p['paper_id']}")
                used[key] = p["paper_id"]

        # Task 1 / Task 2 đúng loại
        w = banks["writing"]
        if p["writing"]["task1"] in w and w[p["writing"]["task1"]].get("task_type") != "task1":
            errors.append(f"{p['paper_id']}: task1 không phải Task 1")
        if p["writing"]["task2"] in w and w[p["writing"]["task2"]].get("task_type") != "task2":
            errors.append(f"{p['paper_id']}: task2 không phải Task 2")

        # Listening: đúng thứ tự Section 1-4, file audio tồn tại và không dùng lại ở đề khác
        for pos, iid in enumerate(refs["listening"], start=1):
            item = banks["listening"].get(iid)
            if not item:
                continue
            m = re.match(r"Section (\d)", item.get("topic", ""))
            if not m or int(m.group(1)) != pos:
                errors.append(f"{p['paper_id']}: {iid} ở vị trí {pos} nhưng topic là '{item.get('topic')}'")
            if len(item.get("questions", [])) != 10:
                errors.append(f"{p['paper_id']}: {iid} có {len(item.get('questions', []))} câu, cần 10")
            name = item.get("audio_url", "").rsplit("/", 1)[-1]
            if not name:
                errors.append(f"{iid}: thiếu audio_url")
                continue
            if not (BANK / "audio" / name).exists():
                errors.append(f"{iid}: thiếu file audio {name}")
            if name in audio_used and audio_used[name][1] != iid:
                errors.append(f"audio {name} dùng chung giữa {audio_used[name][1]} và {iid}")
            elif name in audio_used and audio_used[name][0] != p["paper_id"]:
                errors.append(f"audio {name} dùng chung giữa {audio_used[name][0]} và {p['paper_id']}")
            audio_used[name] = (p["paper_id"], iid)
    return errors


def test_papers_valid():
    errors = check()
    assert not errors, "\n".join(errors)


def test_reordering_bank_files_does_not_change_papers(tmp_path, monkeypatch):
    """Đề được chọn theo item_id, không theo vị trí trong file bank."""
    mock_exam = pytest.importorskip("agent.mock_exam")
    monkeypatch.setattr(mock_exam, "drafts_enabled", lambda: True)  # bank có thể còn là bản nháp

    def snapshot():
        return {
            p["paper_id"]: mock_exam.build_paper(n)
            for n, p in enumerate(load("papers.json"), start=1)
        }

    before = snapshot()
    shuffled = tmp_path / "data/bank"
    shuffled.mkdir(parents=True)
    rng = random.Random(0)
    for skill in SKILLS:
        items = load(f"{skill}.json")
        rng.shuffle(items)
        assert items != load(f"{skill}.json"), f"{skill}: thứ tự không đổi, test vô nghĩa"
        (shuffled / f"{skill}.json").write_text(json.dumps(items), encoding="utf-8")
    shutil.copy(BANK / "papers.json", shuffled / "papers.json")
    monkeypatch.setattr(mock_exam, "ROOT", tmp_path)
    assert snapshot() == before


if __name__ == "__main__":
    errs = check()
    print("OK" if not errs else "\n".join(errs))