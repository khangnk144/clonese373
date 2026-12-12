"""Task 1 process diagrams and maps: bank validation, grader text, other consumers."""

import copy
import json

import pytest

from agent.writing.bank import load_writing_bank
from agent.writing.bank_validation import validate_writing_bank
from agent.writing.diagram_text import describe_diagrams, grader_charts
from agent.writing.graph import build_context
from agent.writing.relevance import keywords, reference_text
from api.writing_routes import item_view
from scripts import validate_bank as vb

PROCESS_IDS = ["wt1-mangrove-propagule-life-cycle", "wt1-cassava-starch-production"]
MAP_IDS = ["wt1-marlow-bay-waterfront-change", "wt1-riverside-park-proposed-plan"]


@pytest.fixture(scope="module")
def bank():
    return {i["item_id"]: i for i in load_writing_bank(allow_drafts=True)}


def reject(item, message):
    with pytest.raises(ValueError, match=message):
        validate_writing_bank([item], allow_drafts=True)


def edited(bank, item_id):
    return copy.deepcopy(bank[item_id])


def test_sample_items_are_approved_with_all_four_variants(bank):
    for item_id in PROCESS_IDS + MAP_IDS:
        item = bank[item_id]
        assert item["source"] == "llm_generated_verified"
        assert item["verification"]["status"] == "approved" and item["verification"]["reviewer"]
    assert [bank[i]["charts"][0]["cycle"] for i in PROCESS_IDS] == [True, False]
    assert [len(bank[i]["charts"]) for i in MAP_IDS] == [2, 2]


def test_disabled_drafts_serve_only_the_approved_items(bank, tmp_path):
    pending = copy.deepcopy(bank[MAP_IDS[0]])
    pending["source"] = "llm_generated"
    pending["verification"] = {"status": "pending_human_review", "reviewer": None, "reviewed_at": None}
    path = tmp_path / "writing.json"
    path.write_text(json.dumps([pending, bank[MAP_IDS[1]]]), encoding="utf-8")
    assert [i["item_id"] for i in load_writing_bank(path, allow_drafts=False)] == [MAP_IDS[1]]


@pytest.mark.parametrize("mutate, message", [
    (lambda c: c.update(cycle=False), "must follow the stage order|share the same grid cell|Flow stages"),
    (lambda c: c["edges"].pop(), "cycle needs an edge"),
    (lambda c: c["edges"].append({"from": "flowers", "to": "ghost"}), "two different existing stages"),
    (lambda c: c["stages"][1].update(id="flowers"), "Duplicate process stage id"),
    (lambda c: c["stages"][0].update(group="nope"), "group is not defined"),
    (lambda c: c["stages"][0].update(col=0, row=0), "omit col/row"),
    (lambda c: c["stages"][0].update(caption=""), "short caption"),
    (lambda c: c.update(chart_type="map"), "Chart type does not match"),
])
def test_cycle_process_rules(bank, mutate, message):
    item = edited(bank, PROCESS_IDS[0])
    mutate(item["charts"][0])
    reject(item, message)


@pytest.mark.parametrize("mutate, message", [
    (lambda c: c["edges"].append({"from": "fibre", "to": "harvest"}), "follow the stage order"),
    (lambda c: c["edges"].remove({"from": "sieve", "to": "fibre"}), "must be connected"),
    (lambda c: c["stages"][1].update(col=0, row=1), "same grid cell"),
    (lambda c: c["stages"][1].pop("col"), "col and row"),
    (lambda c: c["edges"].append({"from": "harvest", "to": "peel"}), "non-empty and unique"),
])
def test_flow_process_rules(bank, mutate, message):
    item = edited(bank, PROCESS_IDS[1])
    mutate(item["charts"][0])
    reject(item, message)


def test_flow_process_must_not_loop(bank):
    item = edited(bank, PROCESS_IDS[1])
    chart = item["charts"][0]
    chart["stages"].append({"id": "x", "label": "X", "caption": "x", "col": 0, "row": 0})
    chart["stages"][-1].update(col=4, row=0)
    chart["edges"] += [{"from": "pack", "to": "x"}]
    validate_writing_bank([item], allow_drafts=True)  # forward edge: still a valid DAG
    chart["edges"].append({"from": "x", "to": "pack"})
    reject(item, "follow the stage order")


@pytest.mark.parametrize("mutate, message", [
    (lambda m: m["features"][0]["geometry"].update(w=700), "outside the 600x420 canvas"),
    (lambda m: m["features"][2]["geometry"].update(points=[[0, 150], [650, 150]]), "outside"),
    (lambda m: m["features"][0].update(id=m["features"][1]["id"]), "Duplicate map feature id"),
    (lambda m: m["features"][0].update(label=" "), "label"),
    (lambda m: m["features"][0].update(type="spaceship"), "Unknown map feature type"),
    (lambda m: m["features"][0].update(type="road"), "polylines"),
    (lambda m: m["features"][2].update(type="building"), "polylines"),
    (lambda m: m["features"][0]["geometry"].update(w=0), "positive w and h"),
    (lambda m: m.update(scale={"metres": 100, "length": 500}), "Map scale"),
    (lambda m: m["features"][0].update(label_at=[700, 10]), "label_at"),
    (lambda m: m["features"][0].update(extra=1), "Invalid map feature"),
])
def test_map_rules(bank, mutate, message):
    item = edited(bank, MAP_IDS[0])
    mutate(item["charts"][0])
    reject(item, message)


def test_two_maps_must_match(bank):
    wide = edited(bank, MAP_IDS[0])
    wide["charts"][1]["width"] = 700
    reject(wide, "same canvas size")
    same = edited(bank, MAP_IDS[0])
    same["charts"][1]["title"] = same["charts"][0]["title"]
    reject(same, "different titles")
    unrelated = edited(bank, MAP_IDS[0])
    for number, feature in enumerate(unrelated["charts"][1]["features"]):
        feature["id"] = f"new-{number}"
    reject(unrelated, "share at least one feature id")
    three = edited(bank, MAP_IDS[0])
    three["charts"].append(copy.deepcopy(three["charts"][0]))
    reject(three, "requires 1 or 2 chart")


def test_map_item_needs_changes_and_only_maps_may_have_them(bank):
    item = edited(bank, MAP_IDS[0])
    item["changes"] = []
    reject(item, "non-empty changes")
    del item["changes"]
    reject(item, "metadata keys")
    process = edited(bank, PROCESS_IDS[0])
    process["changes"] = ["x"]
    reject(process, "metadata keys")


def test_chart_item_cannot_carry_a_diagram_and_vice_versa(bank):
    line = copy.deepcopy(load_writing_bank(allow_drafts=True)[0])
    line["charts"] = edited(bank, PROCESS_IDS[0])["charts"]
    reject(line, "columns and rows|Invalid chart")
    process = edited(bank, PROCESS_IDS[0])
    process["charts"] = edited(bank, MAP_IDS[0])["charts"][:1]
    reject(process, "Chart type does not match")


def test_validate_bank_script_applies_the_same_rules(bank):
    good, out, warn = edited(bank, MAP_IDS[1]), [], []
    vb.check_writing(good, out, warn)
    assert out == []
    good["charts"][0]["features"][1]["geometry"] = {"shape": "rect", "x": 0, "y": 0, "w": 9999, "h": 5}
    del good["changes"]
    vb.check_writing(good, out, warn)
    assert any("outside" in e for e in out) and any("changes" in e for e in out)


def test_process_description_lists_stages_arrows_and_branches(bank):
    cycle = describe_diagrams(bank[PROCESS_IDS[0]])
    assert "6 stages in a continuous cycle" in cycle
    assert '1. Flowers open: Small flowers appear on the mature tree [On the parent tree]' in cycle
    assert '"Mature tree" -> "Flowers open"' in cycle
    assert "repeats continuously" in cycle and "Branch" not in cycle
    flow = describe_diagrams(bank[PROCESS_IDS[1]])
    assert "9 stages in a sequence" in flow
    assert 'Branch: after "Mix with water and sieve" the process splits into "Settle in tanks" and "Fibre residue".' in flow
    assert 'starts at "Harvest roots" and finishes at "Pack" and "Fibre residue"' in flow


def test_map_description_uses_compass_terms(bank):
    text = describe_diagrams(bank[MAP_IDS[0]])
    assert "North is at the top of the map." in text
    assert "- Shore Road (road): runs from the west of the map to the east of the map." in text
    assert "- Open field (field): in the south-west of the map, south-west of the Fish market." in text
    assert "- Pier (bridge): in the north-east of the map" in text
    for line in ("Removed: Trees (trees)", "Added: Hotel (building)", "Added: Pier (bridge)",
                 "Fishing huts (building) becomes Beach cafes (building)",
                 "Car park: moves from the east of the map to the south-east of the map (towards the south)",
                 "Footpath: extended", "Unchanged: Beach, Fish market, Open field, Sea, Shore Road."):
        assert line in text
    proposal = describe_diagrams(bank[MAP_IDS[1]])
    assert "Removed: Playing field" in proposal and "Cafe (building) becomes Visitor centre" in proposal
    assert "Trees: reduced in size" in proposal


def test_description_is_deterministic_and_independent_of_feature_order(bank):
    item = edited(bank, MAP_IDS[1])
    first = describe_diagrams(item)
    assert describe_diagrams(copy.deepcopy(item)) == first
    item["charts"][0]["features"].reverse()
    item["charts"][1]["features"].reverse()
    assert sorted(describe_diagrams(item).splitlines()) == sorted(first.splitlines())


def test_single_map_has_no_changes_section(bank):
    item = edited(bank, MAP_IDS[0])
    item["charts"] = item["charts"][:1]
    text = describe_diagrams(item)
    assert text.startswith("Map 1 of 1") and "Changes from" not in text


def test_grader_gets_text_for_diagrams_and_unchanged_charts_otherwise(bank):
    item = bank[MAP_IDS[0]]
    charts = grader_charts(item)
    assert len(charts) == 1 and set(charts[0]) == {"chart_type", "title", "description"}
    context = build_context(item, "An essay.", {"word_count": 2, "min_words": 150, "flags": []})
    assert "features" not in str(context["charts"]) and "geometry" not in str(context["charts"])
    assert context["charts"][0]["description"] == describe_diagrams(item)
    chart_item = load_writing_bank(allow_drafts=True)[0]
    assert grader_charts(chart_item) is chart_item["charts"]


def test_learner_view_shows_the_diagram_but_never_the_grading_reference(bank):
    view = item_view(bank[MAP_IDS[0]])
    assert view["charts"][0]["chart_type"] == "map"
    assert "changes" not in view and "key_features" not in view


def test_relevance_keywords_come_from_labels(bank):
    assert keywords(bank[PROCESS_IDS[1]])[:2] == ["Harvest roots", "Peel and wash"]
    labels = keywords(bank[MAP_IDS[0]])
    assert {"Fishing huts", "Beach cafes", "Shore Road"} <= set(labels)
    assert "Marlow Bay waterfront, 2006" in reference_text(bank[MAP_IDS[0]])
