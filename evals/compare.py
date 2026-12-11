"""Compare two `evals.run` reports: python -m evals.compare BASELINE.json CURRENT.json [--output PATH]

Case pass/fail is the deciding metric. Any case that passed in the baseline and fails now makes
the verdict REVERT and the exit code 1, even when every aggregate improved. Numeric case metrics
are shown with their deltas for information; they do not decide the verdict."""

import argparse
import json
from pathlib import Path

DECIDING_METRIC = "per-case pass/fail (pass -> fail flips)"
VERSION_FIELDS = ("model", "prompt_version", "data_version")


def flatten(value, prefix=""):
    """Numeric leaves of a metrics dict as {'a.b': number}; booleans, strings and lists are skipped."""
    if isinstance(value, bool):
        return {}
    if isinstance(value, (int, float)):
        return {prefix: value}
    if isinstance(value, dict):
        found = {}
        for key, child in value.items():
            found.update(flatten(child, f"{prefix}.{key}" if prefix else str(key)))
        return found
    return {}


def case_map(report):
    return {row["case"]: row for row in report["cases"]}


def metric_rows(before, after):
    rows = []
    for name in before:
        if name not in after:
            continue
        old = flatten(before[name].get("metrics"))
        new = flatten(after[name].get("metrics"))
        for key in sorted(old.keys() & new.keys()):
            rows.append({"case": name, "metric": key, "baseline": old[key], "current": new[key],
                         "delta": round(new[key] - old[key], 6)})
    return rows


def version_rows(baseline, current):
    before, after = baseline.get("use_cases", {}), current.get("use_cases", {})
    rows = []
    for use_case in sorted(before.keys() | after.keys()):
        for field in VERSION_FIELDS:
            old = before.get(use_case, {}).get(field)
            new = after.get(use_case, {}).get(field)
            # None means the baseline report did not record this use case, so no comparison
            rows.append({"use_case": use_case, "field": field, "baseline": old, "current": new,
                         "changed": old != new if use_case in before else None})
    return rows


def compare(baseline, current):
    before, after = case_map(baseline), case_map(current)
    common = [name for name in after if name in before]
    flips_to_fail = [n for n in common if before[n]["passed"] and not after[n]["passed"]]
    flips_to_pass = [n for n in common if not before[n]["passed"] and after[n]["passed"]]
    new_cases = [n for n in after if n not in before]
    removed = [n for n in before if n not in after]
    counts = {"baseline_passed": baseline["passed"], "baseline_total": baseline["total"],
              "current_passed": current["passed"], "current_total": current["total"],
              "common": len(common), "pass_to_fail": len(flips_to_fail),
              "fail_to_pass": len(flips_to_pass), "new": len(new_cases), "removed": len(removed)}
    verdict = "REVERT" if flips_to_fail else "KEEP"
    reason = (f"{len(flips_to_fail)} case(s) flipped pass -> fail: {', '.join(flips_to_fail)}"
              if flips_to_fail else "no case flipped pass -> fail")
    summary = (f"{counts['baseline_passed']}/{counts['baseline_total']} -> "
               f"{counts['current_passed']}/{counts['current_total']} passed")
    keys = ("timestamp", "git_commit", "git_dirty", "mode", "model")
    return {
        "verdict": verdict, "metric": DECIDING_METRIC,
        "verdict_line": f"{verdict}: {reason}; metric used: {DECIDING_METRIC}; aggregate {summary}",
        "baseline": {key: baseline.get(key) for key in keys},
        "current": {key: current.get(key) for key in keys},
        "counts": counts, "pass_to_fail": flips_to_fail, "fail_to_pass": flips_to_pass,
        "new_cases": new_cases, "removed_cases": removed,
        "metric_deltas": metric_rows(before, after), "versions": version_rows(baseline, current),
    }


def _names(title, names):
    return [f"**{title}** ({len(names)}): " + (", ".join(f"`{n}`" for n in names) or "none"), ""]


def _run_label(run):
    commit = run["git_commit"] or "commit not recorded"
    dirty = {True: ", uncommitted changes", False: ", clean tree", None: ""}[run["git_dirty"]]
    return f"`{commit}`{dirty}, {run['timestamp']}, model {run['model']}."


def to_markdown(result):
    counts = result["counts"]
    lines = [f"**Verdict: {result['verdict_line']}**", "",
             f"Baseline: {_run_label(result['baseline'])}", f"Current: {_run_label(result['current'])}", "",
             "| Count | Baseline | Current |", "|---|---|---|",
             f"| Cases passed | {counts['baseline_passed']} | {counts['current_passed']} |",
             f"| Cases total | {counts['baseline_total']} | {counts['current_total']} |", "",
             f"Common cases {counts['common']}; pass->fail {counts['pass_to_fail']}; "
             f"fail->pass {counts['fail_to_pass']}; new {counts['new']}; removed {counts['removed']}.", ""]
    lines += _names("Flipped pass -> fail", result["pass_to_fail"])
    lines += _names("Flipped fail -> pass", result["fail_to_pass"])
    lines += _names("New cases", result["new_cases"]) + _names("Removed cases", result["removed_cases"])
    changed = [row for row in result["metric_deltas"] if row["delta"]]
    lines += [f"**Numeric metrics** ({len(result['metric_deltas'])} compared, {len(changed)} changed)", "",
              "| Case | Metric | Baseline | Current | Delta |", "|---|---|---|---|---|"]
    lines += [f"| `{r['case']}` | {r['metric']} | {r['baseline']} | {r['current']} | {r['delta']:+g} |"
              for r in result["metric_deltas"] if r["delta"]]
    if not changed:
        lines.append("| (no metric changed) | | | | |")
    lines += ["", "**Versions per use case**", "",
              "| Use case | Field | Baseline | Current | Changed |", "|---|---|---|---|---|"]
    shown = {True: "yes", False: "no", None: "not comparable"}
    lines += [f"| {r['use_case']} | {r['field']} | "
              f"{'not recorded' if r['changed'] is None else r['baseline'] or 'none'} | "
              f"{r['current'] or 'none'} | {shown[r['changed']]} |" for r in result["versions"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--output", type=Path, help="write PATH (JSON) and PATH with .md suffix")
    options = parser.parse_args(argv)
    result = compare(*(json.loads(p.read_text(encoding="utf-8")) for p in (options.baseline, options.current)))
    text = to_markdown(result)
    print(text)
    if options.output:
        options.output.parent.mkdir(parents=True, exist_ok=True)
        options.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        options.output.with_suffix(".md").write_text(text, encoding="utf-8")
    raise SystemExit(1 if result["pass_to_fail"] else 0)


if __name__ == "__main__":
    main()
