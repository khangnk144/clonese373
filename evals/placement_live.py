"""OPTIONAL live UC-01 eval (not part of `evals.run --all`): the simulated profiles with the real
model for Writing/Speaking, so W/S pairs measure the estimator instead of a scripted band.

    uv run python -m evals.placement_live            # calls the configured model (network)
    uv run python -m evals.placement_live --dry-run  # wiring check with the scripted model only
"""

import argparse
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from agent.config import ROOT, Settings
from agent.placement.bank import bank_version
from agent.placement.estimator import PLACEMENT_PROMPT_VERSION
from agent.provider import UITModel
from evals.placement_fixtures import ScriptedPlacementModel, fixture_bank
from evals.placement_metrics import profile_metrics
from evals.placement_profiles import PROFILES
from evals.placement_simulator import run_profile
from evals.repeat import add_repeat_argument, declare, stability


def pair_rows(profile: dict, envelope: dict) -> list[dict]:
    rows = []
    for skill in envelope["result"]["skills"]:
        reference = profile["reference"][skill["skill"]]
        band = skill["band_estimate"]
        rows.append({"profile": profile["profile_id"], "skill": skill["skill"],
                     "reference": reference, "estimate": band,
                     "within_1": None if reference is None else
                     band is not None and abs(band - reference) <= 1.0})
    return rows


def main():
    parser = argparse.ArgumentParser(description="UC-01 live placement eval (optional)")
    parser.add_argument("--dry-run", action="store_true", help="scripted model, no network")
    parser.add_argument("--output", type=Path, default=ROOT / "runtime/evals/placement_live.json")
    add_repeat_argument(parser)
    options = parser.parse_args()
    settings = None if options.dry_run else Settings.load()
    runs, rows, repeated = [], [], {}
    workspace = ROOT / "runtime" / "evals" / "tmp"
    workspace.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="uc01-live-", dir=workspace) as temp:
        declare(options.repeat, PROFILES)
        for index, profile in [(i, p) for i in range(options.repeat) for p in PROFILES]:
            scripted = profile["scripted"]
            model = (ScriptedPlacementModel(scripted["writing"], scripted["speaking"])
                     if settings is None else UITModel(settings))
            workdir = Path(temp) / f"{profile['profile_id']}-run{index}"
            envelope, _, trace = run_profile(profile, workdir, model)
            pairs = pair_rows(profile, envelope)
            # A profile passes when every pair that has a reference band is within 1.0.
            repeated.setdefault(profile["profile_id"], []).append(
                (all(r["within_1"] for r in pairs if r["reference"] is not None), trace))
            if index == 0:  # headline numbers come from the first run
                runs.append((profile, envelope))
                rows.extend(pairs)
            print(f"{profile['profile_id']} {envelope['status']}")
    ws = [r for r in rows if r["skill"] in ("writing", "speaking") and r["reference"] is not None]
    report = {
        "mode": "dry_run_scripted" if settings is None else "live",
        "model": "SCRIPTED_OFFLINE_ONLY" if settings is None else settings.model,
        "timestamp": datetime.now(UTC).isoformat(), "prompt_version": PLACEMENT_PROMPT_VERSION,
        "data_version": bank_version(fixture_bank()), "metrics": profile_metrics(runs),
        "ws_pairs": len(ws), "ws_within_1": sum(bool(r["within_1"]) for r in ws),
        "pairs": rows,
        **({"repeat": stability(repeated, options.repeat)} if options.repeat > 1 else {}),
    }
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"W/S within 1.0: {report['ws_within_1']}/{report['ws_pairs']}; report: {options.output}")


if __name__ == "__main__":
    main()
