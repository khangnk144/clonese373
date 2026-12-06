"""Simulated learner profiles for UC-01 evals. Synthetic, self-written; not real learners.

`reference` = the per-skill band the profile is constructed to represent (None = no reference,
e.g. random R/L answers or a skipped skill). Labels are author-constructed and still need a team
reviewer: fill `label_meta.reviewer` / `reviewed_at` after review; until then the eval reports
`labels_confirmed: false`. Offline W/S bands come from a scripted model (plumbing only)."""

LABEL_META = {"method": "author_constructed", "author": "nhom-38", "reviewer": None,
              "reviewed_at": None}


def _profile(pid, description, reference, seed, rl_model="logistic", skip_per_cluster=0):
    r, listening, w, s = reference
    return {
        "profile_id": pid, "description": description,
        "reference": {"reading": r, "listening": listening, "writing": w, "speaking": s},
        "seed": seed, "rl_model": rl_model, "skip_per_cluster": skip_per_cluster,
        # Offline only: the scripted model returns the reference band (tests plumbing, not accuracy).
        "scripted": {"writing": w if w is not None else 5.0,
                     "speaking": s if s is not None else 5.0},
        "label_meta": dict(LABEL_META),
    }


PROFILES = [
    _profile("P01", "Low band learner (4.0 in every skill)", (4.0, 4.0, 4.0, 4.0), 101),
    _profile("P02", "High band learner (7.5 in every skill)", (7.5, 7.5, 7.5, 7.5), 102),
    _profile("P03", "Skewed: strong Reading 7.0, weak Writing 5.0", (7.0, 6.5, 5.0, 5.5), 103),
    _profile("P04", "Band 6.0, leaves Speaking empty (submits with 0 answers)",
             (6.0, 6.0, 6.0, None), 104),
    # Seed pinned: with it the random learner produces at least one `down` decision.
    _profile("P05", "Random Reading/Listening answers; Writing/Speaking 5.0",
             (None, None, 5.0, 5.0), 105, rl_model="random"),
    _profile("P06", "Spread 4.5", (4.5, 4.5, 4.5, 4.5), 106),
    _profile("P07", "Spread 5.0", (5.0, 5.0, 5.0, 5.0), 107),
    _profile("P08", "Spread 5.5", (5.5, 5.5, 5.5, 5.5), 108),
    _profile("P09", "Spread 6.0", (6.0, 6.0, 6.0, 6.0), 109),
    _profile("P10", "Spread 6.5", (6.5, 6.5, 6.5, 6.5), 110),
    _profile("P11", "Spread 7.0", (7.0, 7.0, 7.0, 7.0), 111),
    _profile("P12", "Spread 8.0", (8.0, 8.0, 8.0, 8.0), 112),
    _profile("P13", "Listening-strong learner", (5.5, 7.0, 5.5, 6.0), 113),
    _profile("P14", "Skips the first 2 items of every cluster", (6.0, 5.5, 6.0, 6.0), 114,
             skip_per_cluster=2),
]
BY_ID = {p["profile_id"]: p for p in PROFILES}
