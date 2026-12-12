"""Paper manifest: validation, distinct papers, publication gating (agent/mock_manifest.py)."""

import copy
import json

import pytest

from agent.config import ROOT
from agent.mock_exam import ExamStore
from agent.mock_manifest import ids_of, load_banks, load_manifest, manifest_report, paper_report
from agent.mock_papers import PaperNotReady, build_paper, paper_catalog
from tests.mock_paper_fixtures import three_paper_bank

REAL = ROOT / "data" / "bank"


@pytest.fixture
def bank(tmp_path):
    return three_paper_bank(tmp_path / "bank")


def report_for(directory, mutate):
    manifest, banks = load_manifest(directory), load_banks(directory)
    mutate(manifest[1], banks)
    return paper_report(manifest[1], banks)


def test_real_manifest_has_no_errors_and_ready_means_complete():
    reports = manifest_report(load_manifest(REAL), load_banks(REAL))
    manifest = load_manifest(REAL)
    for number, report in reports.items():
        assert report["errors"] == [], (number, report["errors"])
        if manifest[number]["status"] == "ready":
            assert report["missing"] == []
    # All three papers are complete and published.
    assert [manifest[n]["status"] for n in (1, 2, 3)] == ["ready", "ready", "ready"]
    assert all(reports[n]["missing"] == [] for n in (1, 2, 3)), reports
    assert [p["ready"] for p in paper_catalog()] == [True, True, True]


def test_no_item_is_shared_between_papers_in_the_real_manifest_or_the_fixture(bank):
    for directory in (REAL, bank):
        ids = [i for p in load_manifest(directory).values() for i in ids_of(p)]
        assert len(ids) == len(set(ids))


def test_papers_assemble_distinct_content(bank):
    papers = [build_paper(n, bank) for n in (1, 2, 3)]
    for skill in ("reading", "listening", "writing"):  # speaking groups are always Part 1-3
        groups = [{q["group"] for q in paper[skill]} for paper in papers]
        assert not (groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2]), skill
    assert [len(p["reading"]) for p in papers] == [40, 40, 40]
    assert [len(p["listening"]) for p in papers] == [40, 40, 40]
    assert len({p["writing"][0]["question_text"] for p in papers}) == 3
    assert len({p["speaking"][0]["question_text"] for p in papers}) == 3


@pytest.mark.parametrize("mutate, fragment", [
    (lambda p, b: p["reading"].__setitem__(0, "rd-nope"), "unknown item id"),
    (lambda p, b: p["listening"].reverse(), "mock_listening_part"),
    (lambda p, b: p["writing"].update(task1="wt2-university-peer-feedback"), "slot is task1"),
    (lambda p, b: p["listening"].__setitem__(0, "ls-urban-heat"), "slot is part 1"),
    (lambda p, b: p["reading"].append("rd-silk-13"), "max 3"),
    (lambda p, b: b["reading"]["rd-silk-13"]["question_groups"].pop(), "cover every question"),
])
def test_manifest_errors(bank, mutate, fragment):
    report = report_for(REAL, mutate)
    assert any(fragment in e for e in report["errors"]), report


def test_counts_must_be_forty_and_gaps_are_reported_as_missing():
    def short_reading(p, banks):
        banks["reading"]["rd-silk-13"]["questions"].pop()
        banks["reading"]["rd-silk-13"]["question_groups"][-1]["question_ids"].pop()

    report = report_for(REAL, short_reading)
    assert any("39 questions, needs 40" in m for m in report["missing"]), report

    report = report_for(REAL, lambda p, b: (p["listening"].__setitem__(1, None), p["reading"].pop()))
    assert "listening part 2: script to author" in report["missing"]
    assert "reading: 1 passage(s) to author" in report["missing"]


def test_item_reused_in_two_papers_is_an_error_for_both(bank):
    manifest = load_manifest(bank)
    manifest[2]["speaking"] = manifest[1]["speaking"]
    reports = manifest_report(manifest, load_banks(bank))
    assert all(any("used 2 times" in e for e in reports[n]["errors"]) for n in (1, 2))
    assert not reports[3]["errors"]


def test_draft_status_blocks_a_complete_paper_and_drafts_off_blocks_unapproved_items(bank, monkeypatch):
    data = json.loads((bank / "mock_papers.json").read_text())
    data["papers"][1]["status"] = "draft"
    (bank / "mock_papers.json").write_text(json.dumps(data))
    with pytest.raises(PaperNotReady, match="đang soạn"):
        build_paper(2, bank)
    items = json.loads((bank / "reading.json").read_text(encoding="utf8"))
    used = next(i for i in items if i["item_id"] == data["papers"][0]["reading"][0])
    used["verification"] = {"status": "pending_human_review", "reviewer": None, "reviewed_at": None}
    (bank / "reading.json").write_text(json.dumps(items), encoding="utf8")
    monkeypatch.setenv("ALLOW_DRAFT_BANK", "0")
    with pytest.raises(PaperNotReady, match="đề nháp"):
        build_paper(1, bank)


def test_old_exams_keep_their_own_paper_copy_when_the_manifest_changes(tmp_path, bank):
    store = ExamStore(tmp_path / "mock.db", bank_dir=bank)
    view = store.create(1)
    data = json.loads((bank / "mock_papers.json").read_text())
    data["papers"][0]["reading"].reverse()
    (bank / "mock_papers.json").write_text(json.dumps(data))
    reopened = store.reopen(view["id"])
    assert [q["question_id"] for q in reopened["questions"]] == [q["question_id"] for q in view["questions"]]
    assert copy.deepcopy(reopened["question_groups"]) == view["question_groups"]
