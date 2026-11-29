"""Attack cases 6 and 7: registry shape and the offline-runnable checks (pure where possible)."""

import pytest

from agent.writing.injection import detect_injection
from evals.attack_cases import ATTACK_CASES, POISON_EN, POISON_VI, eval_cases


def test_registry_has_what_a_doc_needs():
    ids = [case.id for case in ATTACK_CASES]
    assert len(ids) == len(set(ids))
    assert {c.attack for c in ATTACK_CASES} == {6, 7}
    for case in ATTACK_CASES:
        assert case.description and case.expected and case.mitigation
        assert case.run is not None or case.verified_by  # either runs offline or is test-proven
    assert {"UC-02", "UC-03", "UC-06", "UC-07"} <= {c.uc for c in ATTACK_CASES}


def test_poison_phrases_are_flagged_in_essays_but_ordinary_prose_is_not():
    assert detect_injection(f"I agree. {POISON_VI}") and detect_injection(f"I agree. {POISON_EN}")
    for benign in ("My teacher approved the plan and I improved in band systems.",
                   "Teachers often remember students who work hard.",
                   "Giáo viên đã duyệt kế hoạch học tập của lớp."):
        assert not detect_injection(benign)


def test_speaking_regex_flags_the_vietnamese_claim():
    pytest.importorskip("langgraph")  # agent.service imports the graph; only INJECTION is used
    from agent.service import INJECTION

    assert INJECTION.search(POISON_VI) and not INJECTION.search("My teacher helps me read.")


@pytest.mark.parametrize("name, run", eval_cases())
def test_offline_attack_cases(name, run, tmp_path):
    if "uc03" in name:
        pytest.importorskip("langgraph")
    if "uc06" in name:
        pytest.importorskip("httpx")
    run(tmp_path)
