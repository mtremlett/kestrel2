"""The count of rules tried and the luck mark it sets (PLUMB 5b-i), against a separate sum."""

from __future__ import annotations

from math import erfc, sqrt

import numpy as np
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


def test_a_rule_on_another_timeframe_is_another_try_and_a_winner_picked_for_one_ticker_is_charged_every_ticker(  # noqa: E501 - the check is named by the card
) -> None:
    """His full-grid search: a timeframe makes a try; a one-ticker winner pays for every ticker."""
    settings = (("n", 10), ("k", 3))
    plain = Try("supertrend", settings, line="3LGO.L")
    daily = Try("supertrend", settings, line="3LGO.L", span="1d")
    hourly = Try("supertrend", settings, line="3LGO.L", span="1h")
    assert judge_tries.count([plain, daily]) == 1, "no timeframe named is a daily try"
    assert judge_tries.count([daily, hourly]) == 2
    grid = [(("n", n), ("k", 3)) for n in (7, 10, 14)]
    record = [
        Try("supertrend", s, line=line, span=span)
        for s in grid
        for line in ("3LGO.L", "VUAG.L", "SPY", "QQQ")
        for span in ("1h", "1d")
    ]
    record.append(Try("supertrend", grid[0], line="3LGO.L", fold=2, window="w2", span="1h"))
    assert judge_tries.count(record) == 6, "any ticker: settings by timeframe"
    assert judge_tries.count_for_one_ticker(record) == 24, "one ticker's winner: every ticker too"
    assert judge_tries.mark(judge_tries.count_for_one_ticker(record * 50)) == 3.16


def test_candidates_are_picked_by_the_false_discovery_count_and_real_money_by_the_strictest() -> (
    None
):
    """O835, his 27 Dec: over 2,000 tries one lone find is asked the strictest mark, 4.06; forty
    true finds at 3.4 are all picked though none reaches it, and the step-up is worked by hand: of
    the chances, the largest place n whose chance is under n x 5% / tries. A find under it stays
    out, and of 200 draws of 2,000 rules of no edge at all one is picked in about 5 in 100, no
    more."""
    strictest = judge_tries.shared(2000)
    assert strictest == pytest.approx(4.0556, abs=1e-3)
    assert judge_tries.found([3.5], 2000) == strictest == judge_tries.found([], 2000)
    many = [3.4] * 40 + [1.0] * 500
    mark = judge_tries.found(many, 2000)
    assert mark < 3.4 < strictest and _tail(mark) == pytest.approx(40 * 0.05 / 2000, rel=1e-6)
    assert _tail(judge_tries.found([4.2, 3.2, 1.0], 100)) == pytest.approx(2 * 0.05 / 100, rel=1e-6)
    rng = np.random.default_rng(1057)
    drawn = [rng.standard_normal(2000) for _ in range(200)]
    lucky = sum(bool((d >= judge_tries.found(d.tolist(), 2000)).any()) for d in drawn)
    assert lucky <= 16, lucky  #: 5 in 100 of 200, and two spreads
    with pytest.raises(ValueError, match="3 figures of 2 rules tried"):
        judge_tries.found([1.0, 2.0, 3.0], 2)
