"""Assemble a UC-09 mock paper from the manifest (`data/bank/mock_papers.json`)."""

from pathlib import Path

from agent.bank import drafts_enabled
from agent.config import ROOT
from agent.mock_manifest import (
    load_banks,
    load_manifest,
    manifest_report,
)
from agent.question_groups import flatten

BANK_DIR = ROOT / "data" / "bank"
NOT_READY = "Đề {n} chưa sẵn sàng: {why}"


class PaperNotReady(ValueError):
    """The paper is not published or its content is incomplete (HTTP 409)."""


def _approved(item) -> bool:
    return item.get("verification", {}).get("status") == "approved"


def _eligible(item) -> bool:
    return bool(item.get("source") and item.get("license")
                and (drafts_enabled() or _approved(item)))


def paper_status(number, bank_dir=None) -> dict:
    """{"ready": bool, "why": str} from the manifest and the bank, without building the paper."""
    bank_dir = Path(bank_dir or BANK_DIR)
    manifest = load_manifest(bank_dir)
    paper = manifest.get(number)
    if paper is None:
        return {"ready": False, "why": "không có trong manifest"}
    banks = load_banks(bank_dir)
    report = manifest_report(manifest, banks)[number]
    if report["errors"] or report["missing"]:
        todo = [*report["errors"], *report["missing"]]
        return {"ready": False, "why": f"{len(todo)} mục cần xử lý, ví dụ: {todo[0]}"}
    if paper["status"] != "ready":
        return {"ready": False, "why": "đang soạn (status draft)"}
    skills = {"reading": paper["reading"], "listening": paper["listening"]}
    ineligible = [i for s, ids in skills.items() for i in ids if not _eligible(banks[s][i])]
    if ineligible:
        return {"ready": False, "why": f"mục chưa đủ điều kiện (đề nháp bị tắt): {ineligible[0]}"}
    return {"ready": True, "why": ""}


def build_paper(number, bank_dir=None):
    return build_paper_with_meta(number, bank_dir)[0]


def build_paper_with_meta(number, bank_dir=None):
    """(paper, draft_items). Raises PaperNotReady unless the manifest marks the paper ready and
    every item passes the bank and group checks. draft_items is True when any item is unapproved."""
    bank_dir = Path(bank_dir or BANK_DIR)
    status = paper_status(number, bank_dir)
    if not status["ready"]:
        raise PaperNotReady(NOT_READY.format(n=number, why=status["why"]))
    manifest, banks = load_manifest(bank_dir)[number], load_banks(bank_dir)
    used = []
    paper = {"groups": {}}
    for skill in ("reading", "listening"):
        questions, groups = [], []
        for item_id in manifest[skill]:
            item = banks[skill][item_id]
            used.append(item)
            flat, item_groups = flatten(item)
            for g in item_groups:
                g["first"] += len(questions)
                g["last"] += len(questions)
                groups.append(g)
            questions += [dict(q, material=item.get("passage", ""), audio=item.get("audio_url"),
                               group=item["item_id"], topic=item["topic"]) for q in flat]
        paper[skill] = questions
        paper["groups"][skill] = groups
    paper["writing"] = []
    for task in ("task1", "task2"):
        item = banks["writing"][manifest["writing"][task]]
        used.append(item)
        paper["writing"].append(dict(
            question_text=item["prompt"], charts=item.get("charts", []), material="",
            topic=task, group=item["item_id"], task_kind=item.get("question_type")))
    item = banks["speaking"][manifest["speaking"]]
    used.append(item)
    cue = item["cue_card"]
    paper["speaking"] = [
        dict(question_text=q, material="", topic=part, group=part)
        for part, pool in [("Part 1", item["part1"]),
                           ("Part 2", [cue["prompt"] + "\n" + "\n".join(cue["bullets"])]),
                           ("Part 3", item["part3_question_pool"])]
        for q in pool
    ]
    return paper, not all(_approved(i) for i in used)


def paper_catalog(bank_dir=None) -> list[dict]:
    manifest = load_manifest(Path(bank_dir or BANK_DIR))
    return [{"number": n, **paper_status(n, bank_dir)} for n in sorted(manifest)]


__all__ = ["PaperNotReady", "build_paper", "build_paper_with_meta",
           "paper_catalog", "paper_status"]
