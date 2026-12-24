"""RB-407 (a), RB-465: many small edges judged as one account, told and nothing more."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from lab import judge_portfolio, judge_portfolio_rates
from lab.judge_portfolio import Days, Read, Said
from lab.worlds import YEAR

DAYS = 12 * YEAR


def _book(seed: int, sharpe: float) -> Days:
    """Days whose own yearly Sharpe is exactly `sharpe` in every year, so no draw decides."""
    x = np.random.default_rng(seed).standard_normal((DAYS // YEAR, YEAR))
    x = (x - x.mean(axis=1, keepdims=True)) / x.std(axis=1, keepdims=True)
    return np.asarray(0.01 * (x + sharpe / YEAR**0.5)).ravel()


def _judged(books: dict[str, Days]) -> Read:
    market = _book(999, 0.0)
    return judge_portfolio.judge(books, judge_portfolio.Plain(market, market, market))


def test_ten_unalike_edges_pass_together_and_ten_copies_of_one_count_as_one() -> None:
    many = _judged({str(i): _book(i, 1.0) for i in range(10)})
    one, ten = _judged({"a": _book(0, 1.0)}), _judged({str(i): _book(0, 1.0) for i in range(10)})
    assert many.said is Said.PASSED and many.bets > 8 and many.errors > 2 * one.errors
    assert ten.errors == pytest.approx(one.errors) and ten.bets == pytest.approx(one.bets)
    assert one.bets < 1.2


def test_a_pass_one_strong_edge_carries_is_told_as_resting_on_it() -> None:
    """Nine with no edge are never members, so none of them is credited."""
    got = _judged({"strong": _book(0, 1.8)} | {f"none {i}": _book(i, 0.0) for i in range(1, 10)})
    assert got.said is Said.ONE_BET and got.rests_on == ("strong",)
    assert set(got.members) == {"strong"}


def test_members_are_chosen_and_sized_on_the_days_before_alone_and_nothing_is_borrowed() -> None:
    books = np.column_stack([_book(i, 1.2) for i in range(4)])
    later, cut = books.copy(), 8 * YEAR
    later[cut:] = -5 * later[cut:]
    member, other = judge_portfolio.chosen(books), judge_portfolio.chosen(later)
    assert not member[: 5 * YEAR].any() and member[5 * YEAR :].any()
    assert (member[: cut + YEAR] == other[: cut + YEAR]).all()
    before = cut - 5 * YEAR
    days, _ = judge_portfolio.joined(books, member)
    assert (days[:before] == judge_portfolio.joined(later, other)[0][:before]).all()
    level = np.full_like(books, 0.01) * np.where(np.arange(DAYS) % 2, 1, -1)[:, None]
    all_in = judge_portfolio.joined(level, np.ones_like(member))[0]
    assert np.abs(all_in).max() == pytest.approx(0.01), "the parts sum to one account"


def test_marks_a_short_set_or_a_day_that_is_no_number_are_never_read_past() -> None:
    good = Read(3.17, 2.0, 2.0, 2.0, 5.0, {"a": 1}, ())
    assert good.said is Said.PASSED
    for weak in ({"errors": 3.15}, {"past_market": 1.9}, {"past_holding": 1.9}, {"past_rule": 1.9}):
        assert Read(**{**vars(good), **weak}).said is Said.NO
    assert Read(**{**vars(good), "errors": float("nan")}).said is Said.NO
    assert Read(**{**vars(good), "bets": 1.9}).said is Said.ONE_BET
    blank = _book(1, 1.0)
    blank[3] = np.nan
    with pytest.raises(ValueError, match="no number: b"):
        _judged({"a": _book(0, 1.0), "b": blank})
    with pytest.raises(ValueError, match="one set of days"):
        _judged({"a": _book(0, 1.0)[:-1]})
    with pytest.raises(ValueError, match="one set of days"):
        _judged({})


def test_a_planted_pool_of_each_kind_is_made_as_named_and_no_edge_or_rides_never_pass() -> None:
    for make, _ in judge_portfolio_rates.POOLS_OF.values():
        assert len(make(900)) == judge_portfolio_rates.POOL
    for kind in ("10 with no edge", "10 rides"):
        pool = judge_portfolio_rates.POOLS_OF[kind][0](900)
        got = judge_portfolio.judge(pool, judge_portfolio_rates.plain(900))
        assert got.said is Said.NO
        assert "told only" in judge_portfolio.words(got, 10)


def test_no_verdict_size_or_ticket_reads_the_portfolio() -> None:
    lab = Path(judge_portfolio.__file__).parent
    reads = [f.stem for f in lab.glob("*.py") if "judge_portfolio" in f.read_text("utf-8")]
    assert sorted(reads) == ["judge_portfolio", "judge_portfolio_rates"]
