import json

import pytest

from evals.compare import compare, flatten, main, to_markdown
from evals.versions import git_commit, git_dirty, use_case_versions


def report(*rows, use_cases=None, commit="aaa"):
    cases = [{"case": name, "passed": passed, **({"metrics": metrics} if metrics else {})}
             for name, passed, metrics in rows]
    return {"timestamp": "t", "git_commit": commit, "mode": "m", "model": "M", "cases": cases,
            "passed": sum(c["passed"] for c in cases), "total": len(cases),
            "use_cases": use_cases or {}}


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_identical_reports_keep_with_no_changes():
    base = report(("a", True, {"rate": 0.5}), ("b", True, None))
    result = compare(base, base)
    assert result["verdict"] == "KEEP"
    assert result["pass_to_fail"] == result["fail_to_pass"] == []
    assert result["new_cases"] == result["removed_cases"] == []
    assert [r["delta"] for r in result["metric_deltas"]] == [0]


def test_flip_to_fail_reverts_even_when_aggregate_improves():
    base = report(("a", True, None), ("b", False, None), ("c", False, None))
    current = report(("a", False, None), ("b", True, None), ("c", True, None))
    result = compare(base, current)
    assert result["counts"]["baseline_passed"] == 1 and result["counts"]["current_passed"] == 2
    assert result["pass_to_fail"] == ["a"]
    assert result["fail_to_pass"] == ["b", "c"]
    assert result["verdict"] == "REVERT"
    assert "flipped pass -> fail: a;" in result["verdict_line"]
    assert "metric used: per-case pass/fail" in result["verdict_line"]


def test_improvement_without_flip_keeps_and_reports_metric_delta():
    base = report(("a", False, {"acc": {"fill": 0.5}}), ("b", True, {"acc": {"fill": 0.9}}))
    current = report(("a", True, {"acc": {"fill": 0.75}}), ("b", True, {"acc": {"fill": 0.8}}))
    result = compare(base, current)
    assert result["verdict"] == "KEEP"
    assert result["fail_to_pass"] == ["a"]
    deltas = {(r["case"], r["metric"]): r["delta"] for r in result["metric_deltas"]}
    assert deltas == {("a", "acc.fill"): 0.25, ("b", "acc.fill"): -0.1}


def test_new_and_removed_cases_are_listed_not_counted_as_flips():
    base = report(("a", True, None), ("gone", True, None))
    current = report(("a", True, None), ("fresh", False, None))
    result = compare(base, current)
    assert result["new_cases"] == ["fresh"] and result["removed_cases"] == ["gone"]
    assert result["pass_to_fail"] == [] and result["verdict"] == "KEEP"
    assert result["counts"]["common"] == 1


def test_version_rows_mark_changes_and_missing_baseline():
    now = {"UC-02": {"model": "M", "prompt_version": "writing-v1.3", "data_version": "d2"}}
    old = {"UC-02": {"model": "M", "prompt_version": "writing-v1.2", "data_version": "d2"}}
    result = compare(report(("a", True, None), use_cases=old), report(("a", True, None), use_cases=now))
    changed = {(r["use_case"], r["field"]) for r in result["versions"] if r["changed"]}
    assert changed == {("UC-02", "prompt_version")}
    bare = compare(report(("a", True, None)), report(("a", True, None), use_cases=now))
    assert all(r["baseline"] is None and r["changed"] is None for r in bare["versions"])
    assert "| UC-02 | model | not recorded | M | not comparable |" in to_markdown(bare)


def test_flatten_keeps_only_numbers():
    assert flatten({"a": 1, "b": {"c": 2.5, "d": True, "e": "x", "f": [1]}}) == {"a": 1, "b.c": 2.5}


def test_cli_exit_code_and_output_files(tmp_path, capsys):
    base = write(tmp_path / "base.json", report(("a", True, {"n": 1})))
    good = write(tmp_path / "good.json", report(("a", True, {"n": 2})))
    bad = write(tmp_path / "bad.json", report(("a", False, {"n": 2})))
    out = tmp_path / "out" / "cmp.json"
    with pytest.raises(SystemExit) as ok:
        main([str(base), str(good), "--output", str(out)])
    assert ok.value.code == 0
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["verdict"] == "KEEP" and "Verdict: KEEP" in out.with_suffix(".md").read_text(encoding="utf-8")
    with pytest.raises(SystemExit) as flipped:
        main([str(base), str(bad)])
    assert flipped.value.code == 1
    assert "REVERT" in capsys.readouterr().out


def test_run_versions_cover_every_use_case_from_real_constants():
    versions = use_case_versions()
    assert sorted(versions) == ["UC-01", "UC-02", "UC-03", "UC-06", "UC-07", "UC-09", "UC-10", "UC-11"]
    assert versions["UC-02"]["prompt_version"] == "writing-v1.3"
    assert versions["UC-03"]["prompt_version"] == "speaking-v2.1"
    assert versions["UC-07"]["prompt_version"].count("+") == 2
    assert all(v["data_version"] and "missing" not in v["data_version"] for v in versions.values())
    assert versions["UC-11"]["model"] == "NONE"


def test_git_commit_is_a_hash_or_none():
    commit = git_commit()
    assert commit is None or len(commit) == 40


def test_git_dirty_is_a_bool_or_none():
    assert git_dirty() in (True, False, None)


def test_markdown_says_when_a_report_did_not_record_its_commit():
    base = report(("a", True, None))
    del base["git_commit"]
    text = to_markdown(compare(base, report(("a", True, None))))
    assert "Baseline: `commit not recorded`" in text and "Current: `aaa`" in text
