"""Opt-in calibration of the relevance thresholds with the REAL embedder.

Run: RUN_EMBED_TESTS=1 HF_HUB_OFFLINE=1 uv run pytest -q -s tests/test_writing_relevance_calibration.py
The model must already be cached in runtime/models. Numbers are printed with -s.
"""

import os

import pytest

from agent.writing.bank import load_writing_bank
from agent.writing.relevance import (
    MIN_KEYWORD_COVERAGE,
    MIN_SIMILARITY,
    check_relevance,
    keywords,
)
from evals import writing_calibration_essays as cal
from evals import writing_essays as fixtures

PARA = chr(10) * 2  # paragraph break
pytestmark =pytest.mark.skipif(os.getenv("RUN_EMBED_TESTS") != "1",
                                reason="set RUN_EMBED_TESTS=1 (needs the cached model)")


@pytest.fixture(scope="module")
def measured():
    from agent.writing.embedder import LocalEmbedder

    embedder = LocalEmbedder()
    bank = {i["item_id"]: i for i in load_writing_bank(allow_drafts=True)}
    task = {"wt1": [k for k in cal.ON_TOPIC if k.startswith("wt1")],
            "wt2": [k for k in cal.ON_TOPIC if k.startswith("wt2")]}
    groups = {"on_topic": [], "on_topic_long": [], "wrong_prompt": [], "unrelated": [],
              "unrelated_long": [], "fixture_on": [], "fixture_off": [],
              "escape_keywords": [], "escape_prompt": [], "escape_intro_2x": [],
              "escape_intro_6x": []}

    def measure(group, item, essay):
        groups[group].append((item, check_relevance(bank[item], essay, embedder)))

    for item, essays in cal.ON_TOPIC.items():
        long_essay = essays["specific"] + " " + essays["generic"]
        measure("on_topic_long", item, long_essay)
        for kind, essay in essays.items():
            measure("on_topic", item, essay)
            for other in task[item[:3]]:
                if other != item:  # same genre, different prompt
                    measure("wrong_prompt", other, essay)
    names = list(cal.OFF_TOPIC)
    for index, name in enumerate(names):
        pair = cal.OFF_TOPIC[name] + " " + cal.OFF_TOPIC[names[(index + 1) % len(names)]]
        for item in cal.ON_TOPIC:
            measure("unrelated", item, cal.OFF_TOPIC[name])
            measure("unrelated_long", item, pair)
    off_blocks = list(cal.OFF_TOPIC.values())
    for name, essay in cal.OFF_TOPIC.items():
        for item in cal.ON_TOPIC:
            measure("escape_keywords", item, essay + " " + ", ".join(keywords(bank[item])) + ".")
            measure("escape_prompt", item, essay + PARA + bank[item]["prompt"])
    for item, essays in cal.ON_TOPIC.items():
        for times, group in ((2, "escape_intro_2x"), (6, "escape_intro_6x")):
            body = PARA.join(off_blocks[i % 3] for i in range(times))
            measure(group, item, essays["specific"] + PARA + body)
    measure("fixture_on", fixtures.T1_ITEM, fixtures.NORMAL_T1)
    measure("fixture_on", fixtures.T2_ITEM, fixtures.NORMAL_T2)
    measure("fixture_on", fixtures.T2_ITEM, fixtures.SHORT_T2)
    measure("fixture_off", fixtures.T2_ITEM, fixtures.OFF_TOPIC_T2)
    return groups


def flagged(rows):
    return sum(r["off_topic"] for _, r in rows)


def test_report_and_threshold_decisions(measured):
    print(f"\nthresholds: similarity < {MIN_SIMILARITY} AND coverage < {MIN_KEYWORD_COVERAGE}")
    for name, rows in measured.items():
        sims = [r["similarity"] for _, r in rows]
        print(f"{name:14s} n={len(rows):2d} sim min={min(sims):.3f} max={max(sims):.3f} "
              f"mean={sum(sims) / len(sims):.3f}  flagged off_topic={flagged(rows)}/{len(rows)}")
    print("similarity-only sweep (flagged on-topic false / unrelated caught / wrong-prompt caught):")
    for cut in (0.55, 0.58, 0.6, 0.61, 0.62, 0.65, 0.7):
        def below(group, cut=cut):
            return sum(r["similarity"] < cut for _, r in measured[group])
        counts = [f"{below(g)}/{len(measured[g])}" for g in ("on_topic", "unrelated", "wrong_prompt", "escape_intro_2x")]
        print(f"  cut={cut:.2f}: " + "  ".join(counts))

    # No legitimate essay is capped at TA/TR 5 by the code check.
    for group in ("on_topic", "on_topic_long", "fixture_on"):
        assert flagged(measured[group]) == 0
    # Long unrelated essays and the fancy-vocabulary fixture are always caught.
    for group in ("unrelated_long", "fixture_off", "escape_intro_6x"):
        assert flagged(measured[group]) == len(measured[group]), group
    # Short unrelated essays, keyword/prompt padding (same essays, task text stripped) and
    # intro + 2x off-topic body: at most one miss each at MIN_SIMILARITY 0.60 (the policy essay
    # against the plant-pot prompt scores 0.602); the model's task_relevance is the second layer.
    for group in ("unrelated", "escape_keywords", "escape_prompt"):
        assert flagged(measured[group]) >= len(measured[group]) - 1, group
    assert flagged(measured["escape_intro_2x"]) >= len(measured["escape_intro_2x"]) - 3
    # A different prompt of the same genre is only partly separable by similarity: reported,
    # lower-bounded so a regression is noticed. The model's own task_relevance covers the rest.
    assert flagged(measured["wrong_prompt"]) >= 0.75 * len(measured["wrong_prompt"])


def test_margin_on_topic_floor_above_unrelated_ceiling_for_realistic_lengths(measured):
    on = min(r["similarity"] for _, r in measured["on_topic_long"] + measured["fixture_on"])
    off = max(r["similarity"] for _, r in measured["unrelated_long"])
    assert off < MIN_SIMILARITY < on
