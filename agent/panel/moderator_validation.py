"""Code validation of the moderator's answer (the model proposes, code disposes)."""

from agent.panel.models import ModeratorDraft, ModeratorOutput, ResolvedCitation, Usage
from agent.panel.rules import overall_from
from agent.writing.models import CRITERIA_BY_TASK

MIN_JUSTIFICATION_CHARS = 15


def _by_criterion(assessment: dict) -> dict:
    return {c["criterion"]: c for c in assessment["criteria"]}


def resolve_citations(draft: ModeratorDraft, assess_a: dict, assess_b: dict) -> list:
    """Every citation must point at evidence that exists; at least one is required."""
    sources = {"A": _by_criterion(assess_a), "B": _by_criterion(assess_b)}
    resolved = []
    for cite in draft.cited_evidence:
        criterion = sources[cite.examiner].get(cite.criterion)
        if criterion is None or cite.evidence_index >= len(criterion["evidence"]):
            raise ValueError(
                f"Dẫn chứng {cite.examiner}/{cite.criterion}/{cite.evidence_index} không tồn tại; "
                "chỉ trích evidence_index có trong dữ liệu của giám khảo đó.")
        evidence = criterion["evidence"][cite.evidence_index]
        resolved.append(ResolvedCitation(
            examiner=cite.examiner, criterion=cite.criterion, evidence_index=cite.evidence_index,
            quote=evidence["quote"], start_char=evidence["start_char"],
            end_char=evidence["end_char"]))
    return resolved


def validate_moderator(draft: ModeratorDraft, *, task_type: str, assess_a: dict, assess_b: dict,
                       meta: dict) -> ModeratorOutput:
    """Return the validated output or raise ValueError with a rule text (no essay content).

    `meta`: model, prompt_version, run_id, usage (Usage), repairs."""
    citations = resolve_citations(draft, assess_a, assess_b)
    common = {"rationale": draft.rationale, "citations": citations, **meta}
    if draft.decision == "escalate_to_teacher":
        return ModeratorOutput(decision="escalate_to_teacher", valid=True,
                               escalate_reason=draft.escalate_reason, **common)
    if not citations:
        raise ValueError("Cần trích ít nhất một dẫn chứng (examiner, criterion, evidence_index) "
                         "từ một trong hai bản chấm.")
    expected = CRITERIA_BY_TASK[task_type]
    names = [c.criterion for c in draft.criteria]
    if sorted(names) != sorted(expected):
        raise ValueError("Dùng đúng bốn tiêu chí, mỗi tiêu chí một lần: " + ", ".join(expected))
    bands_a = {c["criterion"]: c["band"] for c in assess_a["criteria"]}
    bands_b = {c["criterion"]: c["band"] for c in assess_b["criteria"]}
    final, out_of_range = {}, []
    for criterion in draft.criteria:
        low = min(bands_a[criterion.criterion], bands_b[criterion.criterion])
        high = max(bands_a[criterion.criterion], bands_b[criterion.criterion])
        if not low <= criterion.band <= high:
            reason = (criterion.out_of_range_justification or "").strip()
            if len(reason) < MIN_JUSTIFICATION_CHARS:
                raise ValueError(
                    f"Band {criterion.band} của {criterion.criterion} nằm ngoài khoảng "
                    f"[{low}, {high}] của hai giám khảo; chọn trong khoảng đó hoặc nêu "
                    "out_of_range_justification cụ thể.")
            out_of_range.append(criterion.criterion)
        final[criterion.criterion] = float(criterion.band)
    ordered = {name: final[name] for name in expected}
    return ModeratorOutput(
        decision="resolved", valid=True, criteria=draft.criteria, out_of_range=out_of_range,
        final_bands=ordered, final_overall=overall_from(ordered), **common)


def invalid_output(reason: str, meta: dict) -> ModeratorOutput:
    meta = {**meta, "usage": meta.get("usage") or Usage()}
    return ModeratorOutput(decision="escalate_to_teacher", valid=False,
                           escalate_reason="Moderator không trả kết quả hợp lệ.",
                           validation_error=reason[:500], **meta)
