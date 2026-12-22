"""Root-blocker row 417: the market rung asks a strategy's book against its lines at equal risk."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab import judge_book
from lab.judge_rung_market import MARKET_MARKS, past_own, stands_holdings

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
    """Paper's answer for a book of these days that held these funds."""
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
