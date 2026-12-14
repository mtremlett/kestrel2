"""The count of rules tried and the luck mark it sets (PLUMB 5b-i), against a separate sum."""

from __future__ import annotations

from math import erfc, sqrt

import pytest

from lab import judge_tries
from lab.judge_tries import Try


def _tail(z: float) -> float:
    """The chance of a figure above z, from the error function."""
    return erfc(z / sqrt(2)) / 2


def _bisected(tries: int) -> float:
    """The figure whose tail is 5% over `tries`, found by halving."""
    lo, hi = 0.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _tail(mid) > 0.05 / tries else (lo, mid)
    return max(3.16, lo)


def test_a_rule_with_its_settings_is_one_try_whatever_its_lines_folds_and_windows_and_the_mark_rises_with_the_count(  # noqa: E501 - the check is named by the card
) -> None:
    """Lines, folds, windows and a repeat leave the count; a changed setting adds one; the mark
    follows the count."""
    base = Try("breakout", (("n", 20), ("k", 2)))
    record = [base]
    assert judge_tries.count(record) == 1
    for line, fold, window in [("A", 1, "w1"), ("B", 2, "w2"), ("C", 3, "w3")]:
        record.append(Try("breakout", (("k", 2), ("n", 20)), line, fold, window))
    record.append(base)
    assert judge_tries.count(record) == 1
    record.append(Try("breakout", (("n", 21), ("k", 2))))
    record.append(Try("other", (("n", 20), ("k", 2))))
    assert judge_tries.count(record) == 3
    # folds let into the count on purpose are caught: that count would read 6, not 3
    assert len({(t.rule, tuple(sorted(t.settings)), t.fold) for t in record}) != judge_tries.count(
        record
    )
    assert judge_tries.mark(8) == pytest.approx(3.16)
    assert round(judge_tries.mark(100), 2) == 3.29 == round(_bisected(100), 2)
    for n in (1, 8, 50, 100, 5000):
        assert judge_tries.mark(n) == pytest.approx(_bisected(n), abs=1e-6)
    assert judge_tries.mark(5000) > judge_tries.mark(100)
    with pytest.raises(ValueError, match="0 rules tried"):
        judge_tries.mark(0)
