"""judge_book - THE ONE DAILY ACCOUNT BOOK: what a strategy holds each day becomes one series of
the account's daily returns after costs, in whole pence, idle money in cash, never over-invested.

Each session's holdings are traded at that session's close, whole shares, each trade charged its
costs; the account is marked to the close, so a fall before a sale shows on the days it happened.
Every rung of the new ladder reads this book alone (DECISIONS, 13 Dec: one daily account).

A line's price is in its own currency's small unit and each day's rate turns it into pence; a market
shut that day keeps its last close and is not traded; a split multiplies the shares held, its price
already the day's; a line that falls to a close of 0 is a total loss, booked. A day with no rate for
a line that is held or asked for is refused by name, never guessed."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FULL = 10_000  #: whole account, in basis points of the account
TAKEN = 9_000  #: what `take` invests, a tenth left for costs
PPM = 1_000_000  #: a rate of 1_000_000 is one pound a unit: pence = price * rate // PPM


@dataclass(frozen=True)
class Costs:
    """What one trade costs, in pence: a commission with a floor, and half the spread."""

    commission_bp: int = 5
    minimum: int = 100
    half_spread_bp: int = 5

    def of(self, traded: int) -> int:
        """The pence charged for a trade of `traded` pence, each part rounded half up."""
        commission = max(self.minimum, (traded * self.commission_bp + FULL // 2) // FULL)
        return commission + (traded * self.half_spread_bp + FULL // 2) // FULL


@dataclass(frozen=True)
class Book:
    """The account's equity at each close in pence, and each day's return after costs."""

    equity: tuple[int, ...]
    returns: NDArray[np.float64]


def take(asks: NDArray[np.bool_], places: int) -> NDArray[np.int64]:
    """Weights for lines that ask, an equal share of the account each (a tenth kept back for costs),
    at most `places` a day: when more ask, the lines first in the grid's own order are taken,
    fixed before any result."""
    if places < 1:
        raise ValueError(f"a day needs at least one place: {places}")
    rank = np.cumsum(asks, axis=1)
    return np.where(asks & (rank <= places), TAKEN // places, 0).astype(np.int64)


def _pence(
    price: NDArray[np.int64], rate: NDArray[np.int64], need: NDArray[np.bool_], day: int
) -> NDArray[np.int64]:
    """Each line's share price in pence on `day`, refused by line when a needed one has no rate."""
    if (need & (rate < 1)).any():
        raise ValueError(
            f"day {day} has no pound rate for lines {np.flatnonzero(need & (rate < 1))}"
        )
    pence = price * rate // PPM
    if (need & (price > 0) & (pence < 1)).any():
        under = np.flatnonzero(need & (price > 0) & (pence < 1))
        raise ValueError(f"day {day} prices a share under a penny: lines {under}")
    return pence


def _target(
    worth: int,
    weight: NDArray[np.int64],
    pence: NDArray[np.int64],
    shares: NDArray[np.int64],
    sat: NDArray[np.bool_],
    costs: Costs,
) -> NDArray[np.int64]:
    """The shares each line is to hold: a shut market keeps its holding, a dead line none, and the
    lines trading share only the money the shut ones leave, less the most their trades can cost
    (all of it sold and bought again, a floor a line), weights cut alike if they ask more."""
    live = pence > 0
    ask = np.where(sat & live, weight, 0)
    kept = int(np.where(sat, 0, shares * pence).sum())
    trading = int((sat & ((shares > 0) | (ask > 0))).sum())
    free = worth - kept
    room = max(0, free - costs.of(2 * free) - trading * (costs.minimum + 1))
    if kept and worth * int(ask.sum()) > room * FULL:
        ask = ask * room * FULL // (worth * int(ask.sum()))
    return np.where(sat, worth * ask // (FULL * np.maximum(pence, 1)), np.where(live, shares, 0))


def run(
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    capital: int,
    costs: Costs,
    rates: NDArray[np.int64] | None = None,
    open_: NDArray[np.bool_] | None = None,
    splits: NDArray[np.int64] | None = None,
) -> Book:
    """The account of `capital` pence holding, at each close, `weights` (basis points of the account
    a line, `closes` its prices) in whole shares; `rates` (PPM, pence a unit), `open_` (the market
    sat) and `splits` (shares gained a share held) default to pounds, always open, none; refused
    when a day holds over the whole account or the money to buy it is not there."""
    ones = np.ones(closes.shape, dtype=np.int64)
    rates, splits = (ones * PPM if rates is None else rates), (ones if splits is None else splits)
    sat = np.ones(closes.shape, dtype=np.bool_) if open_ is None else open_
    grids = (weights, rates, sat, splits)
    if closes.ndim != 2 or any(g.shape != closes.shape for g in grids) or (closes < 0).any():
        raise ValueError(f"closes and the rest must be one grid of days by lines: {closes.shape}")
    if ((splits != 1) & ~sat).any() or (splits < 1).any():
        raise ValueError("a split is a whole number of shares each, on a day its market sat")
    shares, last = (
        np.zeros(closes.shape[1], dtype=np.int64),
        np.zeros(closes.shape[1], dtype=np.int64),
    )
    cash, equity = capital, []
    for day, (price, weight) in enumerate(zip(closes, weights, strict=True)):
        if (weight < 0).any() or int(weight.sum()) > FULL:
            raise ValueError(f"day {day} holds {int(weight.sum())} of {FULL} basis points")
        shares, last = shares * splits[day], np.where(sat[day], price, last)
        pence = _pence(last, rates[day], (shares > 0) | (weight > 0), day)
        worth = cash + int((shares * pence).sum())
        target = _target(worth, weight, pence, shares, sat[day], costs)
        trade = (target - shares) * pence
        cash -= int(trade.sum()) + sum(costs.of(abs(int(t))) for t in trade if t)
        if cash < 0:
            raise ValueError(f"day {day} is over-invested by {-cash} pence")
        shares = target
        equity.append(cash + int((shares * pence).sum()))
    prior = [capital, *equity[:-1]]
    return Book(tuple(equity), np.array([e / p - 1 for e, p in zip(equity, prior, strict=True)]))
