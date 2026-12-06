import json

import pytest

from agent.progress.models import BAND_SOURCE_LABELS, ESTIMATE_DISCLAIMER
from agent.reports.collect import collect_week
from agent.reports.compose import (
    EMPTY_MESSAGE,
    compose_report,
    grounding_problems,
    model_suggestions,
    snapshot_hash,
    template_suggestions,
)
from agent.reports.validator import validate_report
from agent.trace import Trace
from tests.reports_support import NOW, WEEK, Env


class Scripted:
    def __init__(self, *responses):
        self.responses, self.calls, self.messages = list(responses), 0, []

    def complete(self, messages, trace, schema=None):
        self.messages.append(messages)
        item = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        if isinstance(item, Exception):
            raise item
        return item if isinstance(item, str) else json.dumps(item)


@pytest.fixture()
def env(tmp_path):
    return Env(tmp_path)


def build(env, learner="l-minhanh", model=None, tmp=None):
    data = collect_week(env.progress, learner, WEEK)
    trace = Trace(env.tmp_path / "traces")
    report, meta = compose_report(data, report_id="r1", run_id="run1", now=NOW, model=model,
                                  trace=trace, class_id="dn-ielts-a")
    return data, report, meta


def test_template_report_has_valid_numbers_and_labels(env):
    data, report, meta = build(env)
    assert meta["source"] == "template" and meta["reason"] == "no_model"
    assert 1 <= len(report.suggestions) <= 4 and not grounding_problems(
        report.suggestions, data)
    result = validate_report(report, env.progress)
    assert result.ok, result.mismatches
    assert result.numbers_checked > 100
    assert result.bands_shown > 0 and result.label_coverage == 1.0
    assert report.disclaimer == ESTIMATE_DISCLAIMER
    assert report.data_snapshot_hash == snapshot_hash(data)


def test_every_seeded_learner_passes_the_validator(env):
    for user in env.auth.list_users():
        if user.role != "learner":
            continue
        _, report, _ = build(env, user.user_id)
        result = validate_report(report, env.progress)
        assert result.ok, (user.user_id, result.mismatches)
        assert result.label_coverage == 1.0


def test_validator_catches_every_kind_of_tampering(env):
    _, report, _ = build(env)
    tampered = report.model_copy(deep=True)
    tampered.timeline["writing"][-1].band = 8.0
    tampered.this_week[0].visible_band = 9.0
    tampered.plan_completion.items[0].done = 9
    tampered.overall = 8.5
    tampered.pending_count = 3
    fields = {m.field for m in validate_report(tampered, env.progress).mismatches}
    assert "timeline.writing." + WEEK.isoformat() + ".band" in fields
    assert any(f.endswith(".visible_band") for f in fields)
    assert {"plan_completion", "overall", "pending_count"} <= fields


def test_validator_catches_missing_label_and_visible_pending_band(env):
    _, report, _ = build(env, "l-thuytien")
    assert validate_report(report, env.progress).ok
    forged = report.model_copy(deep=True)
    forged.this_week[0].visible_band = 7.0  # pending record shown with its AI band
    forged.this_week[0].label = "AI"
    fields = {m.field for m in validate_report(forged, env.progress).mismatches}
    assert any("hidden_band" in f for f in fields) and any(f.endswith(".label") for f in fields)
    leaky = json.loads(report.model_dump_json())
    leaky["this_week"][0]["ai_band"] = 7.0
    assert any(m.field == "learner_visible_leaks"
               for m in validate_report(leaky, env.progress).mismatches)


def test_validator_detects_stale_report_after_a_review(env):
    _, report, _ = build(env, "l-ducthinh")
    assert report.pending_count == 1
    pending = env.progress.pending_for_learners(["l-ducthinh"])[0]
    env.progress.apply_review(pending.record_id, decision="approve", reviewer_id="t-ln")
    result = validate_report(report, env.progress)
    assert not result.ok
    assert {"pending_count", "data_snapshot_hash"} <= {m.field for m in result.mismatches}


def test_empty_week_report_invents_nothing(env):
    data, report, meta = build(env, "l-hoangnam")
    assert report.status == "empty_week" and report.message == EMPTY_MESSAGE
    assert report.this_week == [] and report.plan_completion is None
    assert report.suggestions and not any(ch.isdigit() for s in report.suggestions for ch in s)
    assert validate_report(report, env.progress).ok


def test_model_suggestions_are_used_when_grounded(env):
    model = Scripted({"suggestions": ["Ưu tiên luyện writing.articles trong tuần tới.",
                                      "Làm thêm bài Speaking."]})
    _, report, meta = build(env, model=model)
    assert meta["source"] == "model" and meta["model_calls"] == 1 and meta["repairs"] == 0
    assert report.suggestion_source == "model"
    sent = json.dumps(model.messages[0], ensure_ascii=False)
    assert "writing.articles" in sent and "transcript" not in sent.lower()


def test_ungrounded_number_is_repaired_then_accepted(env):
    model = Scripted({"suggestions": ["Hãy đạt band 8.5 vào tuần sau."]},
                     {"suggestions": ["Hãy giữ Writing ở mức 6.0 và luyện thêm."]})
    _, report, meta = build(env, model=model)
    assert meta["source"] == "model" and meta["model_calls"] == 2 and meta["repairs"] == 1
    assert "6.0" in report.suggestions[0]


def test_invented_weakness_code_falls_back_to_template_after_two_repairs(env):
    model = Scripted({"suggestions": ["Luyện writing.imaginary ngay."]})
    data, report, meta = build(env, model=model)
    assert model.calls == 3 and meta["source"] == "template"
    assert meta["reason"] == "grounding_failed" and report.suggestion_source == "template"
    assert report.suggestions == template_suggestions(data)


@pytest.mark.parametrize("bad", ["not json", '{"suggestions": []}', '{"x": 1}',
                                 '{"suggestions": ["a", "b", "c", "d", "e"]}'])
def test_bad_format_is_repaired_then_template(env, bad):
    model = Scripted(bad)
    _, report, meta = build(env, model=model)
    assert meta["source"] == "template" and meta["reason"] == "bad_format"
    assert model.calls == 3 and validate_report(report, env.progress).ok


def test_model_error_falls_back_without_retrying(env):
    model = Scripted(RuntimeError("down"))
    _, report, meta = build(env, model=model)
    assert model.calls == 1 and meta["reason"] == "model_error"
    assert meta["source"] == "template"


def test_fenced_json_is_accepted(env):
    data = collect_week(env.progress, "l-minhanh", WEEK)
    model = Scripted('```json\n{"suggestions": ["Duy trì nhịp luyện tập."]}\n```')
    suggestions, meta = model_suggestions(data, model, Trace(env.tmp_path / "t"))
    assert meta["source"] == "model" and suggestions == ["Duy trì nhịp luyện tập."]


def test_grounding_accepts_numbers_from_data_only(env):
    data = collect_week(env.progress, "l-quocbao", WEEK)
    assert not grounding_problems(["Hoàn thành 2 bài Writing, mới làm 1."], data)
    assert grounding_problems(["Làm 11 bài mỗi ngày"], data)
    assert not grounding_problems(["Luyện writing.collocation"], data)
    assert BAND_SOURCE_LABELS  # labels exist for every source used by the validator
