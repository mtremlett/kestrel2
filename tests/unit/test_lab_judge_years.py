"""The years read of the one daily book (PLUMB 6-i), against a separate calculation."""

from __future__ import annotations

from datetime import date, timedelta
from math import prod, sqrt

import numpy as np
import pytest

from lab import judge_book, judge_results, judge_rung_years, judge_years


def _weekdays(start: date, end: date) -> tuple[date, ...]:
    """The weekdays from `start` to `end`."""
    return tuple(
        d for n in range((end - start).days + 1) if (d := start + timedelta(n)).weekday() < 5
    )


def _book(returns: list[float]) -> judge_book.Book:
    """A book of these daily returns."""
    return judge_book.Book((), np.array(returns, dtype=np.float64))


def _separate(returns: list[float]) -> tuple[float, float]:
    """A year's gain and its errors from nothing, in plain lists."""
    n, mean = len(returns), sum(returns) / len(returns)
    sd = sqrt(sum((r - mean) ** 2 for r in returns) / (n - 1))
    return prod(1 + r for r in returns) - 1, mean * n / (sd * sqrt(n))


def test_each_whole_years_gain_equals_the_separate_calculation_and_a_part_year_is_never_whole() -> (
    None
):
    """Twenty planted books, each starting in a different month so both ends are part years."""
    rng = np.random.default_rng(11)
    for i in range(20):
        days = _weekdays(date(2012 + i % 3, 2 + i % 10, 3), date(2020 + i % 4, 5 + i % 6, 20))
        rets = [float(x) for x in rng.normal(0.0003, 0.01, len(days))]
        got = judge_years.read(_book(rets), days)
        assert prod(1 + y.span.gain for y in got.years) == pytest.approx(
            prod(1 + r for r in rets), rel=1e-9
        )
        assert sum(y.span.days for y in got.years) == len(days)
        for y in got.years:
            mine = [r for r, d in zip(rets, days, strict=True) if d.year == y.year]
            gain, errors = _separate(mine)
            assert y.span.gain == pytest.approx(gain, abs=1e-12)
            assert y.span.errors == pytest.approx(errors, abs=1e-9)
        assert not got.years[0].whole and not got.years[-1].whole
        assert got.whole == len(got.years) - 2 == sum(y.whole for y in got.years)
        five = {y.year for y in got.years if y.whole}
        five = set(sorted(five)[-5:])
        last = [r for r, d in zip(rets, days, strict=True) if d.year in five]
        assert got.last_five is not None and got.last_five.days == len(last)
        assert got.last_five.gain == pytest.approx(_separate(last)[0], abs=1e-12)
        assert got.last_five.errors == pytest.approx(_separate(last)[1], abs=1e-9)


def test_a_book_under_five_whole_years_has_no_five_year_span_and_dates_must_fit() -> None:
    """Two whole years and no more; refusals by name."""
    days = _weekdays(date(2020, 1, 1), date(2021, 12, 31))
    got = judge_years.read(
        _book([0.001, -0.0005] * (len(days) // 2) + [0.0] * (len(days) % 2)), days
    )
    assert got.last_five is None and got.whole == 2 and [y.year for y in got.years][0] == 2020
    with pytest.raises(ValueError, match="dates"):
        judge_years.read(_book([0.0] * 3), days[:2])
    with pytest.raises(ValueError, match="forward"):
        judge_years.read(_book([0.0] * 2), (days[1], days[0]))


def test_a_year_with_a_hole_is_a_part_year_and_five_years_must_follow_each_other() -> None:
    """A year held in January and December only is not whole; a skipped year breaks the five."""
    days = _weekdays(date(2020, 1, 1), date(2025, 12, 31))
    kept = tuple(d for d in days if not (d.year == 2022 and 2 <= d.month <= 11))
    got = judge_years.read(_book([0.0, 0.001] * (len(kept) // 2) + [0.0] * (len(kept) % 2)), kept)
    assert not {y.year: y.whole for y in got.years}[2022]
    assert got.whole == 5 and got.last_five is None


def test_bad_years_halve_the_size_on_paper_and_the_table_says_so() -> None:
    """A years no halves the size survival named (none named stays none), a yes leaves it; the
    table still names years among what real money refuses, and says what it does on paper."""
    sized = judge_rung_years.sized
    assert sized(0.3, stood=False) == 0.15 and sized(0.3, stood=True) == 0.3
    assert sized(None, stood=False) is None
    rungs = {"years": [False, -2.5, -2.0], "luck": [True, 4.0, 3.16]}
    row = {"strategy": "s", "verdict": "paper trial", "rungs": rungs, "judged": "2026-12-22"}
    said = judge_results.line(row)
    assert "FAILED ON years -2.5" in said and "on paper it halves the size" in said
    good = row | {"rungs": {"years": [True, 1.0, 0.0]}}
    assert "halves" not in judge_results.line(good)
