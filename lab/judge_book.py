"""judge_book - THE ONE DAILY ACCOUNT BOOK: what a strategy holds each day becomes one series of
the account's daily returns after costs, in whole pence, idle money in cash, never over-invested.

A line is traded at the close its rule's ask of it changes, or it has drifted past the one band set
before any result (`_kept`; DECISIONS, 22 Dec), whole shares, each trade charged its costs; the
account is marked to the close, so a fall before a sale shows on the days it happened.
Every rung of the new ladder reads this book alone (DECISIONS, 13 Dec: one daily account).

A line's price is in its own currency's small unit and each day's rate turns it into pence; a market
shut that day keeps its last close and is not traded; a split multiplies the shares held, its price
already the day's; a line that falls to a close of 0 is a total loss, booked. A day with no rate for
a line that is held or asked for is refused by name, never guessed."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import repeat
from operator import add, floordiv, mul, sub
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

FULL = 10_000  #: whole account, in basis points of the account
TAKEN = 9_000  #: what `take` invests, a tenth left for costs
BAND = 500  #: a line's drift is left alone up to 5 points of the account,
A_QUARTER = 4  #: or a quarter of what is asked of it, the less (Swedroe's 5/25 rule), never tuned
PPM = 1_000_000  #: a rate of 1_000_000 is one pound a unit: pence = price * rate // PPM


@dataclass(frozen=True)
class Costs:
    """What one trade costs, in pence: a commission with a floor, and half the spread."""

    commission_bp: int = 5
    minimum: int = 100
    half_spread_bp: int = 5

    def of(self, traded: int) -> int:
        """The pence charged for a trade of `traded` pence, each part rounded half up."""
        commission = (traded * self.commission_bp + FULL // 2) // FULL
        if commission < self.minimum:
            commission = self.minimum
        return commission + (traded * self.half_spread_bp + FULL // 2) // FULL


@dataclass(frozen=True)
class Book:
    """The account's equity at each close in pence, and each day's return after costs."""

    equity: tuple[int, ...]
    returns: NDArray[np.float64]
    held: tuple[tuple[int, ...], ...] = ()  #: the shares of each line held after each day's trades


def take(asks: NDArray[np.bool_], places: int) -> NDArray[np.int64]:
    """Weights for lines that ask, an equal share of the account each (a tenth kept back for costs),
    at most `places` a day: when more ask, the lines first in the grid's own order are taken,
    fixed before any result."""
    if places < 1:
        raise ValueError(f"a day needs at least one place: {places}")
    rank = np.cumsum(asks, axis=1)
    return np.where(asks & (rank <= places), TAKEN // places, 0).astype(np.int64)


def _check(
    day: int,
    weight: NDArray[np.int64],
    shares: list[int],
    split: list[int],
    norate: NDArray[np.bool_],
    thin: NDArray[np.bool_],
) -> list[int]:
    """The shares held after the day's split, refused when the day holds over the whole account,
    or, by line, when a line held or asked for has no rate or a share under a penny."""
    if (weight < 0).any() or int(weight.sum()) > FULL:
        raise ValueError(f"day {day} holds {int(weight.sum())} of {FULL} basis points")
    shares = list(map(mul, shares, split))
    need = np.array([h > 0 or w > 0 for h, w in zip(shares, weight.tolist(), strict=True)])
    if (need & norate).any():
        raise ValueError(f"day {day} has no pound rate for lines {np.flatnonzero(need & norate)}")
    if (need & thin).any():
        raise ValueError(
            f"day {day} prices a share under a penny: lines {np.flatnonzero(need & thin)}"
        )
    return shares


Targets = Iterator[list[int]]


class _Day(NamedTuple):
    """What a day settles before any trade, a list a line: the weight each asks when its market
    sat and it lives, the basis points a share costs, the pence of a share, the pence of a share
    whose market did not sit (nothing otherwise), 1 for a live line kept as it is, and sat; and
    whether any market did not sit."""

    ask: list[int]
    cost: list[int]
    pence: list[int]
    shut: list[int]
    keeps: list[int]
    sat: list[bool]
    shut_any: bool


def _kept(worth: int, day: _Day, shares: list[int], asked: list[int]) -> list[bool]:
    """Whether each line is left as it is: its market is shut, or its rule asks what it `asked` when
    the line could last trade and its drift is inside the band. A dead line is never kept."""
    return [
        k > 0
        or (
            p > 0
            and a == was
            and A_QUARTER * abs(h * c - a * worth) <= worth * min(A_QUARTER * BAND, a)
        )
        for k, p, a, was, h, c in zip(
            day.keeps, day.pence, day.ask, asked, shares, day.cost, strict=True
        )
    ]


def _targets(worth: int, day: _Day, shares: list[int], kept: list[bool], costs: Costs) -> Targets:
    """The shares to hold, the first the money allows: the lines not `kept` alone; else every line
    at what is asked of it, a grown one trimmed to pay; else that short of its costs."""
    rows = zip(day.ask, day.cost, shares, kept, strict=True)
    yield [h if k else a * worth // c for a, c, h, k in rows]
    for short in (False, True):
        yield _target(worth, day, shares, costs, short)


def _target(
    worth: int, day: _Day, shares: list[int], costs: Costs, short: bool = False
) -> list[int]:
    """The shares each line is to hold: a shut market keeps its holding, a dead line none, and the
    lines trading share only the money the shut ones leave, less the most their trades can cost
    (all of it sold and bought again, a floor a line), weights cut alike if they ask more; with no
    market shut, only on a day found `short` of the money for its costs."""
    ask = day.ask
    kept = sum(map(mul, shares, day.shut)) if day.shut_any else 0
    if kept or short:
        trading = sum(s and (h > 0 or a > 0) for h, a, s in zip(shares, ask, day.sat, strict=True))
        free = worth - kept
        room = max(0, free - costs.of(2 * free) - trading * (costs.minimum + 1))
        total = sum(ask)
        if worth * total > room * FULL:
            ask = [a * room * FULL // (worth * total) for a in ask]
    return list(
        map(add, map(floordiv, map(mul, ask, repeat(worth)), day.cost), map(mul, day.keeps, shares))
    )


def _days_pence(
    closes: NDArray[np.int64], rates: NDArray[np.int64], sat: NDArray[np.bool_]
) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Each day's last close of each line, a shut market keeping its last, and it in pence."""
    seen = np.maximum.accumulate(np.where(sat, np.arange(len(closes))[:, None], -1), axis=0)
    last = np.where(seen >= 0, np.take_along_axis(closes, np.maximum(seen, 0), axis=0), 0)
    return last, last * rates // PPM


def _days(
    weights: NDArray[np.int64], pences: NDArray[np.int64], sat: NDArray[np.bool_]
) -> Iterator[_Day]:
    """Each day's `_Day`, all days settled at once."""
    return map(
        _Day._make,
        zip(
            np.where(sat & (pences > 0), weights, 0).tolist(),
            (FULL * np.maximum(pences, 1)).tolist(),
            pences.tolist(),
            np.where(sat, 0, pences).tolist(),
            (~sat & (pences > 0)).astype(np.int64).tolist(),
            sat.tolist(),
            (~sat).any(axis=1).tolist(),
            strict=True,
        ),
    )


def run(
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    capital: int,
    costs: Costs,
    rates: NDArray[np.int64] | None = None,
    open_: NDArray[np.bool_] | None = None,
    splits: NDArray[np.int64] | None = None,
) -> Book:
    """The account of `capital` pence asked to hold, at each close, `weights` (basis points of the
    account a line, `closes` its prices) in whole shares, drift inside the band left alone;
    `rates` (PPM, pence a unit), `open_` (the market sat) and `splits` (shares gained a share held)
    default to pounds, always open, none; refused when a day holds over the whole account or the
    money to buy it is not there; a day with no rate for a line held or asked for, or a
    share under a penny, is refused by line."""
    ones = np.ones(closes.shape, dtype=np.int64)
    rates, splits = (ones * PPM if rates is None else rates), (ones if splits is None else splits)
    sat = np.ones(closes.shape, dtype=np.bool_) if open_ is None else open_
    grids = (weights, rates, sat, splits)
    if closes.ndim != 2 or any(g.shape != closes.shape for g in grids) or (closes < 0).any():
        raise ValueError(f"closes and the rest must be one grid of days by lines: {closes.shape}")
    if ((splits != 1) & ~sat).any() or (splits < 1).any():
        raise ValueError("a split is a whole number of shares each, on a day its market sat")
    last, pences = _days_pence(closes, rates, sat)
    norate, thin = rates < 1, (last > 0) & (pences < 1)
    bad = (weights < 0).any(axis=1) | (weights.sum(axis=1) > FULL)
    odd = (bad | (norate | thin).any(axis=1) | (splits != 1).any(axis=1)).tolist()
    days = _days(weights, pences, sat)
    shares, cash, equity, held = [0] * closes.shape[1], capital, [], []
    asked = [0] * closes.shape[1]  #: of each line, when its market last sat
    for day, (row, split, rare) in enumerate(zip(days, splits.tolist(), odd, strict=True)):
        if rare:
            shares = _check(day, weights[day], shares, split, norate[day], thin[day])
        worth = cash + sum(map(mul, shares, row.pence))
        for target in _targets(worth, row, shares, _kept(worth, row, shares, asked), costs):
            trade = list(map(mul, map(sub, target, shares), row.pence))
            fees = sum(map(costs.of, map(abs, filter(None, trade))))
            if sum(trade) + fees <= cash:
                break
        cash -= sum(trade) + fees
        if cash < 0:
            raise ValueError(f"day {day} is over-invested by {-cash} pence")
        shares = target
        asked = [was if k else a for was, k, a in zip(asked, row.keeps, row.ask, strict=True)]
        held.append(tuple(shares))
        equity.append(worth - fees)
    prior = [capital, *equity[:-1]]
    returns = np.array([e / p - 1 for e, p in zip(equity, prior, strict=True)])
    return Book(tuple(equity), returns, tuple(held))
