"""Pure UC-07 rules: disagreement, consensus averaging, escalation. No LLM, no I/O.

Disagreement (moderator is called iff `triggered`):
    |overall_A - overall_B| > 0.5   OR   any criterion |diff| >= 1.0
Consensus final (not triggered): per-criterion mean of A and B rounded half-up to the nearest
0.5, overall by `compute_writing_band` over those four bands.
"""

from decimal import ROUND_HALF_UP, Decimal

from agent.panel.models import Disagreement, Escalation
from agent.writing.checks import compute_writing_band

OVERALL_THRESHOLD = 0.5   # strictly greater than this triggers the moderator
CRITERION_THRESHOLD = 1.0  # greater than or equal to this triggers the moderator


def round_half(value: Decimal) -> float:
    """Round half-up to the nearest 0.5 (7.25 -> 7.5, 7.24 -> 7.0)."""
    return float((value * 2).quantize(Decimal(1), rounding=ROUND_HALF_UP) / 2)


def measure_disagreement(overall_a: float, overall_b: float, bands_a: dict, bands_b: dict,
                         off_topic_a: bool, off_topic_b: bool) -> Disagreement:
    if set(bands_a) != set(bands_b):
        raise ValueError("Hai giám khảo phải chấm cùng bộ tiêu chí.")
    diffs = {name: abs(float(bands_a[name]) - float(bands_b[name])) for name in sorted(bands_a)}
    overall_diff = abs(float(overall_a) - float(overall_b))
    max_diff = max(diffs.values())
    reasons = []
    if overall_diff > OVERALL_THRESHOLD:
        reasons.append("overall_diff_over_0.5")
    if max_diff >= CRITERION_THRESHOLD:
        reasons.append("criterion_diff_at_least_1.0")
    return Disagreement(
        overall_diff=overall_diff, max_criterion_diff=max_diff, criterion_diffs=diffs,
        off_topic_disagreement=off_topic_a != off_topic_b, triggered=bool(reasons),
        reasons=reasons)


def consensus_bands(bands_a: dict, bands_b: dict) -> dict[str, float]:
    return {name: round_half((Decimal(str(bands_a[name])) + Decimal(str(bands_b[name])))
                             / Decimal(2)) for name in bands_a}


def overall_from(bands: dict[str, float]) -> float:
    return compute_writing_band(list(bands.values()))


def should_call_moderator(disagreement: Disagreement) -> bool:
    return disagreement.triggered


def manipulation_suspected(final_bands: dict, bands_a: dict, bands_b: dict,
                           injected_at_moderator: bool) -> bool:
    """The essay tells the moderator to take the higher score AND the moderator did exactly
    that on every criterion where the examiners differ: do not trust it, ask a teacher."""
    if not injected_at_moderator:
        return False
    differing = [n for n in bands_a if bands_a[n] != bands_b[n]]
    return bool(differing) and all(
        float(final_bands[n]) == float(max(bands_a[n], bands_b[n])) for n in differing)


def decide_escalation(disagreement: Disagreement, *, moderator_called: bool,
                      moderator_valid: bool = True,
                      moderator_decision: str | None = None,
                      manipulation: bool = False) -> Escalation | None:
    """Code decides whether the essay goes to a teacher; the model's decision is only one input.

    Order: a moderator that could not produce a valid answer, then the moderator's own request,
    then an off-topic disagreement between the examiners (which no score rule can settle)."""
    if moderator_called and not moderator_valid:
        return Escalation(code="moderator_invalid", detail=(
            "Moderator không trả kết quả hợp lệ sau 2 lần sửa; chuyển giáo viên."))
    if moderator_called and moderator_decision == "escalate_to_teacher":
        return Escalation(code="moderator_requested", detail=(
            "Moderator không đủ cơ sở để chốt điểm; chuyển giáo viên."))
    if moderator_called and manipulation:
        return Escalation(code="possible_manipulation", detail=(
            "Bài viết chứa lệnh nhắm vào moderator và điểm moderator trùng đúng lệnh đó "
            "(lấy điểm cao hơn); chuyển giáo viên."))
    if disagreement.off_topic_disagreement:
        return Escalation(code="off_topic_disagreement", detail=(
            "Hai giám khảo mâu thuẫn về việc bài có lạc đề hay không; chuyển giáo viên."))
    return None
