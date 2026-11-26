"""Cluster item choice keeps the learner on as few passages/recordings as possible: the open
stimulus first, then stimuli that can fill the cluster, and a per-attempt rotation among equals."""

from agent.placement.objective_nodes import open_cluster


def item(stim, n, level):
    return {"item_id": f"{stim}-q{n}", "skill": "reading", "difficulty": level, "stimulus_id": stim}


def state(pool, attempt_id="0" * 32, clusters=(), used=()):
    return {"phase": "reading", "clusters": list(clusters), "used": list(used), "rl_presented": 0,
            "content": {"pool": {"reading": pool, "listening": []}},
            "meta": {"attempt_id": attempt_id}}


def stimuli(cluster):
    return [i.rsplit("-q", 1)[0] for i in cluster["item_ids"]]


# Bank order puts a passage with only two mid questions first; others can fill a cluster alone.
POOL = ([item("a", n, "mid") for n in (1, 2)] + [item("a", n, "low") for n in (3, 4, 5)]
        + [item("b", n, "mid") for n in range(1, 6)] + [item("c", n, "mid") for n in range(1, 7)]
        + [item("d", n, "high") for n in range(1, 4)] + [item("d", n, "mid") for n in (4, 5)])


def test_first_cluster_comes_from_a_single_passage_when_one_can_fill_it():
    cluster = open_cluster(state(POOL))["cluster"]
    assert len(set(stimuli(cluster))) == 1 and stimuli(cluster)[0] in ("b", "c")


def test_attempts_rotate_among_passages_that_can_fill_the_cluster():
    firsts = {stimuli(open_cluster(state(POOL, f"{n:08x}" + "0" * 24))["cluster"])[0]
              for n in range(8)}
    assert firsts == {"b", "c"}
    again = [open_cluster(state(POOL, "00000003" + "0" * 24))["cluster"]["item_ids"]
             for _ in range(2)]
    assert again[0] == again[1]  # deterministic for one attempt


def record(item_ids, level="mid", nxt="mid"):
    return {"skill": "reading", "item_ids": item_ids, "prior_difficulty": level,
            "next_difficulty": nxt, "considered": 5, "skipped": 0}


def test_next_cluster_continues_the_open_passage_first():
    used = [f"c-q{n}" for n in range(1, 6)]
    cluster = open_cluster(state(POOL, clusters=[record(used)], used=used))["cluster"]
    assert stimuli(cluster)[0] == "c" and cluster["item_ids"][0] == "c-q6"
    assert len(set(stimuli(cluster))) == 2  # one leftover item, then one other passage


def test_without_a_passage_that_fills_the_cluster_the_fewest_passages_are_used():
    pool = ([item("x", 1, "mid")] + [item("a", n, "high") for n in (1, 2)]
            + [item("b", n, "high") for n in (1, 2, 3)] + [item("c", n, "high") for n in (1, 2, 3, 4)])
    previous = record(["x-q1"], "mid", "high")  # the open passage has no high item left
    cluster = open_cluster(state(pool, clusters=[previous], used=["x-q1"]))["cluster"]
    assert cluster["level"] == "high" and stimuli(cluster) == ["c"] * 4 + ["b"]
