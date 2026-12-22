"""judge_book - THE ONE DAILY ACCOUNT BOOK: what a strategy holds each day becomes one series of
the account's daily returns after costs, in whole pence, idle money in cash, never over-invested.

A line is traded at the close its rule's ask of it changes, or it has drifted past the one band set
before any result (`_kept`; DECISIONS, 22 Dec), whole shares, each trade charged its costs; the
account is marked to the close, so a fall before a sale shows on the days it happened.
Every rung of the new ladder reads this book alone (DECISIONS, 13 Dec: one daily account).

A line's price is in its own currency's small unit and each day's rate turns it into pence; a market
shut that day keeps its last close and is not traded; a split multiplies the shares held, its price
already the day's; a line that falls to a close of 0 is a total loss, booked. A day with no rate for
a line that is held or asked for is refused by name, never guessed. A strategy may name `How` it
trades: at the open and not the close, and in fixed sums; unsaid, all is as above."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import repeat
from math import ceil
from operator import add, floordiv, mul, sub
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.orders import CONVERSION, FEES, HALF_SPREAD, SLIPPAGE, STOP_SLIPS

FULL = 10_000  #: whole account, in basis points of the account
TAKEN = 9_000  #: what `take` invests, a tenth left for costs
BAND = 500  #: a line's drift is left alone up to 5 points of the account,
A_QUARTER = 4  #: or a quarter of what is asked of it, the less (Swedroe's 5/25 rule), never tuned
PPM = 1_000_000  #: a rate of 1_000_000 is one pound a unit: pence = price * rate // PPM


def table(currency: str) -> tuple[int, int, int]:
    """The desk's one cost table for a plain London line quoted in pounds or in dollars, as
    `Costs` takes it, each part rounded up, so a trade here is never cheaper than there: the
    commission with the exchange's fee (and the change of dollars), the least of it with the
    clearing (dollars read as pounds, dearer than the truth), and the half spread and slippage."""
    fee = FEES[("LSE", currency)]
    turned = CONVERSION if currency != "GBP" else 0
    return (
        ceil((fee.of_value + fee.market + turned) * FULL),
        ceil((fee.minimum + fee.market_least + fee.clearing) * 100),
        ceil((HALF_SPREAD + SLIPPAGE) * FULL),
    )


POUNDS = table("GBP")
A_STOP = ceil((HALF_SPREAD + STOP_SLIPS * SLIPPAGE) / (HALF_SPREAD + SLIPPAGE))  #: its slip, times


@dataclass(frozen=True)
class Costs:
    """What one trade costs, in pence: a commission with a floor, and half the spread with the
    slippage. Unsaid, the desk's own table for a pound line."""

    commission_bp: int = POUNDS[0]
    minimum: int = POUNDS[1]
    half_spread_bp: int = POUNDS[2]

    def of(self, traded: int) -> int:
        """The pence charged for a trade of `traded` pence, each part rounded half up."""
        commission = (traded * self.commission_bp + FULL // 2) // FULL
        if commission < self.minimum:
            commission = self.minimum
        return commission + (traded * self.half_spread_bp + FULL // 2) // FULL

    def stopped(self, traded: int) -> int:
        """The same for a resting stop's sale, which slips further, as the desk's table says."""
        return replace(self, half_spread_bp=A_STOP * self.half_spread_bp).of(traded)


@dataclass(frozen=True)
class Book:
    """The account's equity at each close in pence, and each day's return after costs."""

    equity: tuple[int, ...]
    returns: NDArray[np.float64]
    held: tuple[tuple[int, ...], ...] = ()  #: the shares of each line held after each day's trades


@dataclass(frozen=True, eq=False)
class How:
    """How a strategy trades where its card says other than the close: `fills`, the price each day's
    trades are done at, in the closes' own unit, 0 for none that day (then the close); `fixed`, a
    weight is a part of the starting capital and what it bought is never topped up or trimmed;
    `stops`, the level resting through each day, 0 for none, met by that day's `lows`: a line that
    fills at or under it is not bought, one held is sold there, and one whose low meets it later is
    sold at it. The book remembers no stop: what is asked the next day is traded."""

    fills: NDArray[np.int64] | None = None
    fixed: bool = False
    stops: NDArray[np.int64] | None = None
    lows: NDArray[np.int64] | None = None

    def days(self, part: slice) -> How:
        """The same on some of the days."""
        fills, stops, lows = (
            None if g is None else g[part] for g in (self.fills, self.stops, self.lows)
        )
        return How(fills, self.fixed, stops, lows)


AT_CLOSE = How()  #: every strategy that says nothing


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


def _kept(
    worth: int, day: _Day, shares: list[int], asked: list[int], fixed: bool = False
) -> list[bool]:
    """Whether each line is left as it is: its market is shut, or its rule asks what it `asked` when
    the line could last trade and its drift is inside the band (any drift, when it holds `fixed`
    sums). A dead line is never kept."""
    if fixed:
        rows = zip(day.keeps, day.pence, day.ask, asked, strict=True)
        return [k > 0 or (p > 0 and a == was) for k, p, a, was in rows]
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


def _fixed(
    worth: int, capital: int, day: _Day, shares: list[int], kept: list[bool], costs: Costs
) -> Targets:
    """The shares to hold in fixed sums: a line not `kept` at its part of the starting `capital`,
    else at what the money the kept ones leave can pay for; a kept one is never touched."""
    rows = list(zip(day.ask, day.cost, shares, kept, strict=True))
    yield [h if k else a * capital // c for a, c, h, k in rows]
    asks = [0 if k else a * capital // FULL for a, _, _, k in rows]
    free = worth - sum(h * p for h, p, k in zip(shares, day.pence, kept, strict=True) if k)
    room = max(0, free - costs.of(2 * free) - len(rows) * (costs.minimum + 1))
    total = max(1, sum(asks))
    yield [
        h if k else ask * min(room, total) * FULL // (total * c)
        for ask, (_, c, h, k) in zip(asks, rows, strict=True)
    ]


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
    closes: NDArray[np.int64], rates: NDArray[np.int64], sat: NDArray[np.bool_], how: How
) -> tuple[NDArray[np.int64], NDArray[np.int64], NDArray[np.bool_]]:
    """Each line in pence at each day's last close, a shut market keeping its last, and at the
    price it trades at that day; and whether either is a price under a penny."""
    seen = np.maximum.accumulate(np.where(sat, np.arange(len(closes))[:, None], -1), axis=0)
    last = np.where(seen >= 0, np.take_along_axis(closes, np.maximum(seen, 0), axis=0), 0)
    marks = last * rates // PPM
    if how.fills is None:
        return marks, marks, (last > 0) & (marks < 1)
    at = np.where(sat & (how.fills > 0), how.fills, last)
    fills = at * rates // PPM
    return marks, fills, ((last > 0) & (marks < 1)) | ((at > 0) & (fills < 1))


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


def _resting(
    how: How, sat: NDArray[np.bool_], rates: NDArray[np.int64], pences: NDArray[np.int64]
) -> tuple[NDArray[np.bool_], NDArray[np.int64]]:
    """Where a line trades at or under its stop, and the pence of each stop met later in its day
    (nothing where none is); refused when stops come without lows, or without the fill they rest
    from: a low may be older than a trade at the close."""
    if how.stops is None:
        return np.zeros(sat.shape, dtype=np.bool_), np.zeros(sat.shape, dtype=np.int64)
    if how.lows is None or how.lows.shape != sat.shape or how.stops.shape != sat.shape:
        raise ValueError(f"stops need the days' lows, one grid of days by lines: {sat.shape}")
    if how.fills is None:
        raise ValueError("stops need the day's own fills: a low may be older than its close")
    blind = sat & (how.stops > 0) & ((how.fills < 1) | (how.lows < 1))
    if blind.any():
        day = int(np.argmax(blind.any(axis=1)))
        raise ValueError(
            f"day {day} has a stop and no fill or no low for lines {np.flatnonzero(blind[day])}"
        )
    level = how.stops * rates // PPM
    rests = sat & (how.stops > 0)
    under = rests & (pences <= level)
    met = rests & ~under & (how.lows > 0) & (how.lows <= how.stops)
    return under, np.where(met, level, 0)


def _trade(
    targets: Targets, shares: list[int], pence: list[int], cash: int, costs: Costs
) -> tuple[list[int], int, int]:
    """The first of the targets the cash pays for (else the last), its money and its fees."""
    for target in targets:
        trade = list(map(mul, map(sub, target, shares), pence))
        fees = sum(map(costs.of, map(abs, filter(None, trade))))
        if sum(trade) + fees <= cash:
            break
    return target, sum(trade), fees


def _sold(
    shares: list[int], asked: list[int], stop: list[int], cash: int, costs: Costs
) -> tuple[list[int], list[int], int]:
    """After each resting stop met that day (its pence, nothing where none): the shares left, what
    was asked (nothing, so the next ask is traded afresh) and the cash with the sales in it."""
    gone = [h * s for h, s in zip(shares, stop, strict=True) if h and s]
    return (
        [0 if s else h for h, s in zip(shares, stop, strict=True)],
        [0 if s else a for a, s in zip(asked, stop, strict=True)],
        cash + sum(gone) - sum(map(costs.stopped, gone)),
    )


def _refuse(closes: NDArray[np.int64], sat: NDArray[np.bool_], *grids: NDArray[Any]) -> None:
    """Refused: grids not all days by lines as the closes are, a price under nothing, or a split
    (the last grid but one) that is no whole number or falls on a day its market did not sit."""
    if closes.ndim != 2 or any(g.shape != closes.shape for g in (sat, *grids)):
        raise ValueError(f"closes and the rest must be one grid of days by lines: {closes.shape}")
    splits, fills = grids[-2:]
    if (closes < 0).any() or (fills < 0).any():
        raise ValueError(f"a price is under nothing in a grid of {closes.shape}")
    if ((splits != 1) & ~sat).any() or (splits < 1).any():
        raise ValueError("a split is a whole number of shares each, on a day its market sat")


def run(
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    capital: int,
    costs: Costs,
    rates: NDArray[np.int64] | None = None,
    open_: NDArray[np.bool_] | None = None,
    splits: NDArray[np.int64] | None = None,
    how: How | None = None,
) -> Book:
    """The account of `capital` pence asked to hold, each day, `weights` (basis points of the
    account a line, `closes` its prices) in whole shares, drift inside the band left alone;
    `rates` (PPM, pence a unit), `open_` (the market sat), `splits` (shares gained a share held) and
    `how` it trades default to pounds, always open, none, at the close; refused when a day holds
    over the whole account or the money to buy it is not there; a day with no rate for a line held
    or asked for, or a share under a penny, is refused by line."""
    ones, how = np.ones_like(closes), how or AT_CLOSE
    rates, splits = (ones * PPM if rates is None else rates), (ones if splits is None else splits)
    sat = ones > 0 if open_ is None else open_
    _refuse(closes, sat, weights, rates, splits, closes if how.fills is None else how.fills)
    marks, pences, thin = _days_pence(closes, rates, sat, how)
    norate, bad = rates < 1, (weights < 0).any(axis=1) | (weights.sum(axis=1) > FULL)
    odd = (bad | (norate | thin).any(axis=1) | (splits != 1).any(axis=1)).tolist()
    under, met = _resting(how, sat, rates, pences)
    asks = _days(np.where(under, 0, weights), pences, sat)
    days = zip(asks, splits.tolist(), odd, marks.tolist(), met.tolist(), strict=True)
    shares, cash, equity, held = [0] * closes.shape[1], capital, [], []
    asked = [0] * closes.shape[1]  #: of each line, when its market last sat
    for day, (row, split, rare, mark, stop) in enumerate(days):
        if rare:
            shares = _check(day, weights[day], shares, split, norate[day], thin[day])
        worth = cash + sum(map(mul, shares, row.pence))
        kept = _kept(worth, row, shares, asked, how.fixed)
        targets = (
            _fixed(worth, capital, row, shares, kept, costs)
            if how.fixed
            else _targets(worth, row, shares, kept, costs)
        )
        shares, paid, fees = _trade(targets, shares, row.pence, cash, costs)
        cash -= paid + fees
        if cash < 0:
            raise ValueError(f"day {day} is over-invested by {-cash} pence")
        asked = [was if k else a for was, k, a in zip(asked, row.keeps, row.ask, strict=True)]
        if how.stops is not None:
            shares, asked, cash = _sold(shares, asked, stop, cash, costs)
        held.append(tuple(shares))
        equity.append(cash + sum(map(mul, shares, mark)))
    prior = [capital, *equity[:-1]]
    returns = np.array([e / p - 1 for e, p in zip(equity, prior, strict=True)])
    return Book(tuple(equity), returns, tuple(held))
