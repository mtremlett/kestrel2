"""Root-blocker row 417: the market rung asks a strategy's book against its lines at equal risk."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_strategies
from lab.judge_holdings import Holdings
from lab.judge_rung_market import MARKET_MARKS, holdings, past_own, stands_holdings

DAYS = 2500


def _asked(edge: float) -> bool:
    """Ten funds rising together and a cash fund; a book half in the ten held equally, half in
    cash, with a day of its own beside; the rung asked of the book on the funds' closes."""
    rng = np.random.default_rng(417)
    common = rng.normal(0.0006, 0.009, DAYS)
    funds = [common + rng.normal(0.0, 0.004, DAYS) for _ in range(10)]
    moves = np.stack([*funds, np.zeros(DAYS)])
    closes = np.round(1_000_000 * np.exp(np.cumsum(np.log1p(moves), axis=1))).astype(np.int64)
    over = closes[:, 1:] / closes[:, :-1] - 1
    book = 0.5 * over.mean(axis=0) + rng.normal(edge, 0.003, DAYS - 1)
    return stands_holdings(judge_book.Book((), np.r_[0.0, book]), closes.T, dict(MARKET_MARKS))


def test_a_half_risk_edge_passes_the_market_rung_and_a_plain_half_holder_does_not() -> None:
    """In a market rising every year, a book half in the funds held equally and half in cash,
    with a true edge of its own, is refused today only because the funds held at full size rise
    faster than its edge; held at the book's own risk what is left is its edge, and it passes.
    A half holder with no edge of its own is refused either way."""
    assert _asked(0.0003)
    assert not _asked(0.0)


def _funds(*rises: float) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Funds that move apart, each with its own daily rise, then a cash fund that earns nothing:
    their moves, read back from whole prices, and those prices."""
    rng = np.random.default_rng(506)
    moves = np.stack([*(rng.normal(r, 0.01, DAYS) for r in rises), np.zeros(DAYS)], axis=1)
    closes = np.round(1_000_000 * np.cumprod(1 + moves, axis=0)).astype(np.int64)
    return closes[1:] / closes[:-1] - 1, closes


def _own(days: NDArray[np.float64], closes: NDArray[np.int64], traded: list[int]) -> bool:
    """The rung's own-funds answer for a book of these days that held these funds."""
    held = np.zeros(closes.shape, dtype=np.int64)
    held[:, traded] = 10_000 // len(traded)
    book = judge_book.Book((), np.r_[0.0, days])
    return past_own(book, held, closes, dict(MARKET_MARKS))


def test_one_fund_is_read_past_its_own_share_and_the_market_stays_the_market_untraded() -> None:
    """Gold rising each year while US shares go nowhere. Holding gold has no link to the shares, so
    it stands past the market; it is refused as only its share of gold. A true gain of its own
    beside half of gold passes. A strategy of US shares alone is not set beside itself held: with
    the same gain it passes, a plain holder does not. One that never held a fund is refused."""
    over, closes = _funds(0.0, 0.0008)
    gain = np.random.default_rng(1).normal(0.0004, 0.003, len(over))
    holder = judge_book.Book((), np.r_[0.0, over[:, 1]])
    assert stands_holdings(holder, closes, dict(MARKET_MARKS), [0]), "shares alone let it in"
    assert not _own(over[:, 1], closes, [1])
    assert _own(0.5 * over[:, 1] + gain, closes, [1])
    assert _own(0.5 * over[:, 0] + gain, closes, [0]) and not _own(over[:, 0], closes, [0])
    assert not _own(gain, closes, [2]), "cash alone is no fund traded"


def test_a_ride_whose_leftover_is_sure_but_tiny_is_refused_and_a_yearly_two_hundredths_stands() -> (
    None
):
    """A book at half the shares with 0.16% a year beside it and next to no swing of its own, as
    the surest of 200 planted rides had (seed 185): sure by its errors, worth nothing, refused.
    The same book with 2% a year beside it stands."""
    over, closes = _funds(0.0003, 0.0012)
    quiet = np.random.default_rng(185).normal(0.0, 0.00001, len(over))
    for traded in ([0], [1]):  #: the shares themselves, and gold past its own share
        ride = 0.5 * over[:, traded].mean(axis=1) + quiet
        assert not _own(ride + 0.0016 / 252, closes, traded), traded
        assert _own(ride + 0.02 / 252, closes, traded), traded


def test_the_funds_it_held_are_set_beside_it_held_equally_too_and_no_other_fund_and_not_cash() -> (
    None
):
    """Two funds that rise a lot and one that falls. A little of the two with a gain beside it is
    past its share of them but not past the two held at its own risk: refused, whatever the third
    did. A gain four times as big stands. One fund and cash are one fund."""
    over, closes = _funds(0.002, 0.002, -0.004)
    gain = np.random.default_rng(2).normal(0.0, 0.003, len(over))
    gain += 0.0004 - gain.mean()
    little = 0.1 * (over[:, 0] + over[:, 1])
    assert not _own(little + gain, closes, [0, 1])
    assert _own(little + gain + 0.0012, closes, [0, 1])
    assert _own(0.2 * over[:, 0] + gain, closes, [0]) and _own(
        0.2 * over[:, 0] + gain, closes, [0, 3]
    )


def test_no_day_in_one_more_fund_gets_a_refused_book_through() -> None:
    """Three hundred books: two funds held unevenly, with a small gain or none beside them. Each
    that is refused is asked again with one day's hundredth in one more fund, rising, falling or
    flat, and in all three: not one passes for it. Before 23 Dec the falling fund let some through,
    for it pulled down the equal mix the book must beat."""
    over, closes = _funds(0.002, 0.001, 0.004, -0.004, 0.0)
    marks, refused, passed = dict(MARKET_MARKS), 0, 0
    for seed in range(300):
        rng = np.random.default_rng(23_000 + seed)
        first, second = 0.1 * rng.random(2)
        days = first * over[:, 0] + second * over[:, 1]
        days = days + rng.normal(rng.choice([0.0, 0.0006, 0.0016]), 0.003, len(over))
        book, held = judge_book.Book((), np.r_[0.0, days]), np.zeros(closes.shape, dtype=np.int64)
        held[:, 0], held[:, 1] = round(10_000 * first), round(10_000 * second)
        if past_own(book, held, closes, marks):
            passed += 1
            continue
        refused += 1
        for more in ([2], [3], [4], [2, 3, 4]):
            token = held.copy()
            token[1_000, more] = 100
            assert not past_own(book, token, closes, marks), (seed, more)
    assert refused > 100 and passed > 30


def _board_says(asked: NDArray[np.int64], closes: NDArray[np.int64]) -> bool:
    """The whole market rung on a rule that asks these holdings, by the board's own path."""
    days = tuple(date(2000, 1, 3) + timedelta(n) for n in range(len(closes)))
    judge_strategies.register("held", closes, asked, warm=1)
    said = holdings(Holdings("held", closes, days), dict(MARKET_MARKS))
    judge_strategies.REGISTERED.clear()
    return said


def test_a_day_in_a_second_fund_or_a_fixed_mix_leaves_a_holder_no_better_than_its_funds() -> None:
    """Shares that rise a little and gold that rises twice as fast, on forty markets. Gold held all
    along, the same with one day's hundredth in the shares, and a fixed fifth in the shares are each
    refused on every one: before, the token day let gold through. A rule that knows which of the two
    does better next month, and holds that one, stands on every one."""
    let = {"gold": 0, "a token day": 0, "a fixed mix": 0, "knows": 0}
    for seed in range(40):
        rng = np.random.default_rng(10_000 + seed)
        moves = np.column_stack(
            [rng.normal(0.0003, 0.01, DAYS), rng.normal(0.0006, 0.01, DAYS), np.full(DAYS, 4e-5)]
        )
        closes = np.rint(1_000_000 * np.exp(np.cumsum(moves, axis=0))).astype(np.int64)
        asked = {name: np.zeros(closes.shape, dtype=np.int64) for name in let}
        asked["gold"][:, 1] = asked["a token day"][:, 1] = 9_000
        asked["a token day"][1_000, 0] = 100
        asked["a fixed mix"][:] = (1_800, 7_200, 0)
        month = closes[::21, :2]
        gains = np.vstack([month[1:] / month[:-1], [[1.0, 1.0]]])
        best = np.repeat(gains.argmax(axis=1), 21)[:DAYS]
        asked["knows"][np.arange(DAYS), best] = 9_000
        for name, holds in asked.items():
            let[name] += _board_says(holds, closes)
    assert let == {"gold": 0, "a token day": 0, "a fixed mix": 0, "knows": 40}
