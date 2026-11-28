"""SM-2 against the PUBLISHED algorithm text (P. Wozniak, SuperMemo 2, 1990;
https://www.gwern.net/docs/www/www.supermemo.com/89c4aa4e8e1fada3b52b9f6ceccda5a327f56037.html):

  I(1) = 1;  I(2) = 6;  I(n) = I(n-1) * EF
  EF' = EF + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)),  EF never below 1.3
  q < 3: restart the repetitions "without changing the E-Factor"; for q = 4 EF does not change.

Independent of the team's Fraction reference in test_srs.py. Vectors are chosen where the published
text is unambiguous: the order of the EF update vs the interval, and "rounded up" vs half-up
rounding, only matter from the third repetition on with EF != 2.5 (see the last test)."""

import pytest

from agent.srs.sm2 import CardState, next_state


def run(qualities, state=None):
    state, out = state or CardState(), []
    for quality in qualities:
        state = next_state(state, quality)
        out.append((state.interval, state.ease, state.repetitions))
    return out


def test_quality_4_keeps_ef_and_grows_by_ef_each_repetition():
    assert run([4] * 5) == [(1, 2.5, 1), (6, 2.5, 2), (15, 2.5, 3), (38, 2.5, 4), (95, 2.5, 5)]


@pytest.mark.parametrize("quality, expected_ef", [(5, 2.6), (4, 2.5), (3, 2.36)])
def test_ef_change_matches_the_published_formula(quality, expected_ef):
    assert run([quality])[0] == (1, expected_ef, 1)


def test_first_two_intervals_are_1_then_6_whatever_the_quality():
    assert [(i, r) for i, _, r in run([5, 5])] == [(1, 1), (6, 2)]
    assert [(i, r) for i, _, r in run([3, 3])] == [(1, 1), (6, 2)]
    assert run([5, 5]) == [(1, 2.6, 1), (6, 2.7, 2)]
    assert run([3, 3]) == [(1, 2.36, 1), (6, 2.22, 2)]


@pytest.mark.parametrize("quality", [0, 1, 2])
def test_failure_restarts_without_changing_ef(quality):
    state = CardState(ease=2.1, interval=30, repetitions=5)
    assert next_state(state, quality) == CardState(2.1, 1, 0)


def test_after_a_failure_the_sequence_starts_again_at_1_then_6():
    assert run([4, 4, 4, 1, 4, 4]) == [
        (1, 2.5, 1), (6, 2.5, 2), (15, 2.5, 3), (1, 2.5, 0), (1, 2.5, 1), (6, 2.5, 2)]


def test_ef_never_drops_below_1_3():
    efs = [ef for _, ef, _ in run([3] * 12)]
    assert efs[:9] == [2.36, 2.22, 2.08, 1.94, 1.8, 1.66, 1.52, 1.38, 1.3]
    assert set(efs[8:]) == {1.3}
    assert min(ef for _, ef, _ in run([0, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3])) >= 1.3


def test_known_rounding_convention_difference_with_the_published_text():
    """The published text rounds fractional intervals UP (ceil); agent/srs/sm2.py documents and
    uses round-half-up. They agree on every vector above and differ only on fractions < .5:
    6 * 2.36 = 14.16 -> published 15, implemented 14. Kept as implemented (documented in
    docs/uc06-vocab-srs.md); change both this test and sm2.py together if the team adopts ceil."""
    state = CardState(ease=2.36, interval=6, repetitions=2)
    assert next_state(state, 4).interval == 14  # published SM-2 would give 15
