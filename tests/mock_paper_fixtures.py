"""A temporary bank directory with three complete mock papers, built from the real bank items.

The fixture keeps a fixed three-paper bank so tests do not depend on how the real manifest is filled; tests (clock, listening order,
API on other papers) point `ExamStore(bank_dir=...)` here. Items are renamed per paper by a plain
string replace of the item id, which also renames question ids, group ids and template placeholders."""

import json
import shutil
from pathlib import Path

from agent.config import ROOT

BANK = ROOT / "data" / "bank"
READING = ["rd-green-roofs-11", "rd-wayfinding-12", "rd-silk-13"]
LISTENING = ["ls-cooking-class", "ls-river-volunteers", "ls-campus-bikes", "ls-urban-heat"]
WRITING = [("wt1-da-nang-study-spaces", "wt2-university-peer-feedback"),
           ("wt1-can-tho-clothing-repairs", "wt2-grocery-substitution-delivery-fees"),
           ("wt1-hue-exercise-classes", "wt2-walking-tour-photo-stops")]
SPEAKING = ["sp-riverside", "sp-transport", "sp-learning"]


def _clone(items, ids, suffix):
    text = json.dumps([i for i in items if i["item_id"] in ids])
    for item_id in ids:
        text = text.replace(item_id, item_id + suffix)
    return json.loads(text)


def three_paper_bank(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("writing", "speaking"):
        shutil.copy(BANK / f"{name}.json", directory / f"{name}.json")
    papers = []
    banks = {s: json.loads((BANK / f"{s}.json").read_text(encoding="utf8"))
             for s in ("reading", "listening")}
    clones = {"reading": [], "listening": []}
    for n in (1, 2, 3):
        suffix = f"-p{n}"
        clones["reading"] += _clone(banks["reading"], READING, suffix)
        clones["listening"] += _clone(banks["listening"], LISTENING, suffix)
        papers.append({"number": n, "status": "ready",
                       "reading": [i + suffix for i in READING],
                       "listening": [i + suffix for i in LISTENING],
                       "writing": {"task1": WRITING[n - 1][0], "task2": WRITING[n - 1][1]},
                       "speaking": SPEAKING[n - 1]})
    for skill, items in clones.items():
        (directory / f"{skill}.json").write_text(json.dumps(items), encoding="utf8")
    (directory / "mock_papers.json").write_text(json.dumps({"version": 1, "papers": papers}),
                                                encoding="utf8")
    return directory
