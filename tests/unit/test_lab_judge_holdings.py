"""A strategy's own book against the cash hurdle: idle money is paid what the hurdle takes off."""

from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_book, judge_luck, judge_strategies
from lab.judge_holdings import Holdings
from lab.judge_rung import BOOK_PENCE

YEAR, DAYS = 252, 2520
KINDS = judge_strategies.KINDS
CASH = 1.02 ** (1 / YEAR)  #: the cash fund pays two in a hundred a year
NAME = "planted holdings"
LEG = (judge_book.Costs().commission_bp + judge_book.Costs().half_spread_bp) / judge_book.FULL


def _closes(first: NDArray[np.float64]) -> NDArray[np.int64]:
    """Ten lines in whole pence: the first as given, eight flat, and cash rising every day."""
    flat = np.full((DAYS, KINDS - 2), 1_000_000.0)
    cash = 1_000_000 * CASH ** np.arange(DAYS)
    return np.asarray(np.rint(np.column_stack([first, flat, cash])), dtype=np.int64)


def _own(closes: NDArray[np.int64], decided: NDArray[np.int64]) -> tuple[judge_book.Book, int]:
    judge_strategies.register(NAME, closes, decided)
    return Holdings(NAME, closes, ()).own_book()


def _plain(closes: NDArray[np.int64], decided: NDArray[np.int64]) -> NDArray[np.float64]:
    """The daily returns after costs of the same holdings, idle money earning nothing."""
    held = np.vstack([np.zeros((1, KINDS), dtype=np.int64), decided[:-1]])
    return judge_book.run(closes, held, BOOK_PENCE, judge_book.Costs()).returns


def _hurdle(closes: NDArray[np.int64]) -> NDArray[np.float64]:
    return np.append(0.0, closes[1:, -1] / closes[:-1, -1] - 1)


def test_a_rarely_invested_book_is_charged_the_hurdle_on_its_invested_days_alone() -> None:
    #: all of a flat line one night in ten: a tenth of the hurdle and every cost, no more
    closes = _closes(np.full(DAYS, 10_000.0))
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[::10, 0] = judge_book.TAKEN
    book, trades = _own(closes, decided)
    paid, year = _plain(closes, decided).sum(), DAYS / YEAR
    assert trades == 2 * DAYS // 10
    assert paid / year == pytest.approx(-50.4 * 0.9 * LEG, rel=1e-2), "every cost is still there"
    assert (book.returns.sum() - paid) / year == pytest.approx(-0.0198 * 0.1 * 0.9, rel=1e-2)


def test_cash_alone_comes_out_at_exactly_nothing_over_the_hurdle() -> None:
    closes = _closes(np.full(DAYS, 1_000_000.0))
    book, trades = _own(closes, np.zeros(closes.shape, dtype=np.int64))
    assert trades == 0
    assert not book.returns.any()
    #: bought as the fund itself, it earns the hurdle less its own costs, never more
    fund = np.zeros(closes.shape, dtype=np.int64)
    fund[:, -1] = judge_book.TAKEN
    bought, _ = _own(closes, fund)
    assert -2 * LEG < bought.returns.sum() < -0.8 * LEG


def test_a_fully_invested_book_is_not_changed_at_all() -> None:
    moves = 0.01 * np.random.default_rng(0).standard_normal(DAYS)
    closes = _closes(1_000_000 * np.exp(np.cumsum(moves)))
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[:, 0] = judge_book.FULL
    book, _ = _own(closes, decided)
    #: from the day it is first bought (its first decision is held from the next session)
    assert np.array_equal(book.returns[2:], (_plain(closes, decided) - _hurdle(closes))[2:])


def test_a_line_that_grew_past_its_ask_is_paid_cash_only_on_what_is_truly_idle() -> None:
    #: half asked, drifted to 54.5%: the hurdle is paid back on 45.5% of the account, not on half
    first = np.full(DAYS, 1_000_000.0)
    first[2:] = 1_200_000
    closes = _closes(first)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[:, 0] = 5_000
    book, trades = _own(closes, decided)
    assert trades == 1
    assert book.returns[3:].sum() == pytest.approx(-_hurdle(closes)[3:].sum() * 6 / 11, rel=2e-3)


@pytest.mark.parametrize("seed", range(5))
def test_a_rarely_invested_book_with_no_edge_is_still_refused_by_luck(seed: int) -> None:
    moves = 0.01 * np.random.default_rng(seed).standard_normal(DAYS)
    closes = _closes(1_000_000 * np.exp(np.cumsum(moves - 0.01**2 / 2)))
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[(np.arange(DAYS) // 5) % 10 == 0, 0] = judge_book.TAKEN
    book, trades = _own(closes, decided)
    got = judge_luck.read(book, 0.0, trades, 3.16)
    assert isinstance(got, judge_luck.Read)
    assert got.figure < 3.16


def _held(name: str, closes: NDArray[np.int64], days: tuple[date, ...]) -> NDArray[np.int64] | str:
    """The holdings the board makes, or the words it was refused with."""
    try:
        return Holdings(name, closes, days).held()
    except ValueError as fault:
        return str(fault)


def test_each_of_the_four_is_held_at_its_authors_month_ends_under_its_own_name_and_daily_under_its_old(  # noqa: E501 - the check is named by the card
) -> None:
    days = tuple(
        d for d in (date(2020, 1, 1) + timedelta(n) for n in range(1100)) if d.weekday() < 5
    )
    moves = np.random.default_rng(7).normal(0.0004, 0.01, (len(days), judge_strategies.KINDS))
    closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
    dates = np.array(days, dtype="datetime64[D]")
    month = dates.astype("datetime64[M]")
    first_session = np.r_[True, month[1:] != month[:-1]]
    for name in judge_strategies.THE_FOUR:
        daily = Holdings(name, closes, days).held()
        assert np.array_equal(daily, judge_strategies.held(name, closes)), name
        monthly = _held(f"{name} at month ends", closes, days)
        assert not isinstance(monthly, str), f"{name}: its month-end form was refused: {monthly}"
        assert np.array_equal(monthly, judge_strategies.held(name, closes, dates)), name
        moved = (np.diff(monthly, axis=0) != 0).any(axis=1)
        assert moved.any() and not moved[~first_session[1:]].any(), name
        with pytest.raises(ValueError, match="at month ends"):
            Holdings(f"{name} at month ends", closes, ()).held()
