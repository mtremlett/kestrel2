"""judge_told - WHAT IS SAID BESIDE A STRATEGY'S FINAL ANSWER, information and never a gate: its
gain before and after costs, its worst fold (canon B6), the largest account the
volume of the lines it trades would carry, and how often random entries did as well
(`random_entry`).

All are read from the one daily book every rung is asked of, at that book's own costs; the gain
before costs alone is from the same holdings booked at none."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from itertools import combinations
from math import isfinite, sqrt
from statistics import NormalDist
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.orders import LIQUIDITY
from desk.store import Bar
from lab import (
    card_board,
    card_rows,
    judge_rung_command,
    judge_rung_market,
    judge_rung_walk,
    random_entry,
)
from lab.judge_book import Book, Costs
from lab.judge_holdings import Holdings
from lab.rung_cpcv import EMBARGO, HELD_OUT, STRETCHES, _split
from lab.worlds import YEAR

Grid = NDArray[np.int64]
IMPACT = 1.0  #: Y of cost = Y * daily volatility * sqrt(share of volume), Y of order one
NONE_SEEN = "no unseen evidence: its row does not say the last day its author saw"


class Printed(NamedTuple):
    """A yearly gain after cash over the days judged, and over the held days before them."""

    after: float
    before: float


class _Free(Holdings):
    """The same strategy with every trade free: its holdings, days and prices, no cost charged."""

    def book(self, capital: int, costs: Costs, held: NDArray[np.int64] | None = None) -> Book:
        """Its one daily book at no cost, whatever costs are asked."""
        free = replace(costs, commission_bp=0, minimum=0, half_spread_bp=0)
        return super().book(capital, free, held)


class Told(NamedTuple):
    """The figures; one not made is None and its reason a fault, never left out."""

    worst_fold: float | None  #: a year's gain beyond cash, as a part of the account
    capacity: float | None  #: pounds of account, the strategy at its full size
    faults: tuple[str, ...]
    edge_gone: float | None = None  #: pounds of account at which costs take all of its gain
    market: tuple[float, float] | None = None  #: the market rung's errors left, and a year's gain
    walk: str = ""  #: what the walk chose, and whether the rule was asked for peeking
    printed: Printed | None = None  #: None where nothing is held before the judged days
    random: str = ""  #: how often random buys did as well, in `random_entry`'s words
    gains: tuple[float, float] | None = None  #: a year's over cash, before costs and after
    named: bool = False  #: its row names the last day its author saw (`judged_from`)
    prices: str = ""  #: one digest of the closes, fills and days of its whole book
    years: float | None = None  #: first judged day to last; None where no day was given

    def words(self) -> str:
        """The figures as the board's row says them, each fault named."""
        fold = "unread" if self.worst_fold is None else f"{self.worst_fold:+.2%} a year"
        pounds = "unread" if self.capacity is None else f"about {self.capacity:,.0f} pounds"
        gone = "unread" if self.edge_gone is None else f"about {self.edge_gone:,.0f} pounds"
        mark = judge_rung_market.REAL_MONEY
        if self.market is None:
            left = "unread"
        else:
            errors, gain = self.market
            left = f"{errors:.2f} errors against a mark of {mark:.2f}, {gain:+.2%} a year"
        if self.printed is not None:
            since = f"{self.printed.after:+.2%} a year, before {self.printed.before:+.2%} a year"
        elif any(fault.startswith("no book") for fault in self.faults):
            since = "unread"
        else:
            since = "no days before"
        if self.gains is None:
            paid = "gain over cash before and after costs unread"
        else:
            free, net = self.gains
            paid = (
                f"gain over cash {free:+.2%} a year before costs, {net:+.2%} after, "
                f"costs took {free - net:.2%} a year"
            )
        return (
            f"; told: {paid} (costs assumed from the desk's table, none measured), "
            f"worst fold {fold}, capacity {pounds}, edge gone at {gone}, "
            f"left after the market {left}, since printed {since}"
            + ("" if self.years is None else _seen(self.years))
            + ("" if self.named else f"; {NONE_SEEN}")
            + f"; {self.walk}" * bool(self.walk)
            + f"; {self.random or 'random entries: unread'}"
            + "".join(f" ({fault})" for fault in self.faults)
        )


def _seen(years: float) -> str:
    """The most often a weak, middling and strong true edge could clear the real-money mark: the
    edge times the root of the years, less the mark, on the bell curve; other rungs still apply."""
    mark = judge_rung_market.REAL_MONEY
    strengths = (0.4, 0.7, 1.0)  #: weak, middling, strong: a yearly Sharpe
    weak, middling, strong = (
        f"{100 * NormalDist().cdf(edge * sqrt(years) - mark):.0f}" for edge in strengths
    )
    edges = "{}, {} or {}".format(*strengths)
    return (
        f"; a true edge of yearly Sharpe {edges} is seen at best "
        f"{weak}, {middling} and {strong} in 100 over its {years:.1f} years"
    )


def _years(days: Sequence[date]) -> float | None:
    return (days[-1] - days[0]).days / 365.25 if days else None


def volumes(read: Sequence[Sequence[Bar]], days: Sequence[date]) -> Grid:
    """The shares each line traded each day, a day a row; 0 where none are recorded."""
    by_day = [{bar.day: int(bar.volume) for bar in bars} for bars in read]
    return np.array([[held.get(day, 0) for held in by_day] for day in days], dtype=np.int64)


def card_volumes(name: str, door: card_board.Door, days: Sequence[date]) -> Grid:
    """The same for a faithful card's own funds, in the order of `card_board.read`'s grid: read here
    because that file is under every frozen card's mark, and a figure only told unfreezes none."""
    funds = judge_rung_command.funds_of(name)
    return volumes([card_board._bars(door, fund, True) for fund in funds], days)


def told(h: Holdings, traded: Grid | None) -> Told:
    """Both figures of one strategy's own book, `traded` the day's volume of each of its lines."""
    named, prices, years = names_day(h.name), _prices(h.whole), _years(h.days)
    try:
        book, _ = h.own_book()
    except ValueError as fault:  #: figures only told never stop the board: the fault is named
        return Told(None, None, (f"no book: {fault}",), named=named, prices=prices, years=years)
    worst, capacity = _worst_fold(book), None if traded is None else _capacity(book, traded)
    faults = ["folds: too few days held"] if worst is None else []
    if capacity is None:
        faults.append("capacity: no volume read")
    edge = None if traded is None else cost_capacity(book, np.array(h.closes), traded)
    if edge is None and traded is not None:
        faults.append("edge gone: a trade with no volume read")
    market = judge_rung_market.left(h)
    if market is None:
        faults.append("left after the market: nothing to read")
    faults += [f"{fund.line}: {fund.why}" for fund in judge_rung_command.refused(h)]
    walked = judge_rung_walk.words(h)
    fills = None if h.how is None else h.how.fills
    random = random_entry.said(np.array(book.held), h.closes, fills)
    printed, gains = _printed(h, book), _gains(h, book)
    figures = (worst, capacity, tuple(faults), edge, market, walked, printed, random, gains)
    return Told(*figures, named, prices, years)


def _prices(h: Holdings) -> str:
    """The one name of the prices a book is made on: other closes, fills or days, another name."""
    fills = None if h.how is None else h.how.fills
    whole = hashlib.sha256(repr((h.days, h.closes.shape, fills is None)).encode())
    whole.update(h.closes.tobytes())
    whole.update(b"" if fills is None else fills.tobytes())
    return whole.hexdigest()


def names_day(name: str) -> bool:
    """Whether a card's row names the last day its author saw; a catalogue rule names none."""
    if name not in card_board.names():
        return False
    return "judged_from" in card_rows.one(name, card_rows.CARDS).says


def _gains(h: Holdings, book: Book) -> tuple[float, float]:
    """A year's mean gain over cash of the strategy's holdings booked free, and of its `book`."""
    free = _Free(*h).own_book()[0]
    return float(np.mean(free.returns)) * YEAR, float(np.mean(book.returns)) * YEAR


def _printed(h: Holdings, book: Book) -> Printed | None:
    """A strategy judged from its printed day: its gain a year over the days judged beside its
    gain over every held day before them, each from its own book; None where none are before."""
    whole = h.whole
    before = len(whole.days) - len(h.days)
    if whole is h or before <= 0:
        return None
    earlier = whole.own_book()[0].returns[:before]
    return Printed(float(np.mean(book.returns)) * YEAR, float(np.mean(earlier)) * YEAR)


def _worst_fold(book: Book) -> float | None:
    """The least mean gain of any two held-out sixths of the days from the first holding, cut as
    the cpcv rung cuts trades: a day in the embargo after a cut is purged where the cut is made."""
    on = np.array(book.held).any(axis=1)
    gains = book.returns[int(on.argmax()) :] if on.any() else book.returns[:0]
    n = len(gains)
    if n < EMBARGO or not np.isfinite(gains).all():
        return None
    cuts = [n * k // STRETCHES for k in range(1, STRETCHES)]
    spans = [
        (sum(c <= i - n // EMBARGO for c in cuts), sum(c <= i for c in cuts), Decimal(gain))
        for i, gain in enumerate(gains.tolist())
    ]
    outs = combinations(range(STRETCHES), HELD_OUT)
    return float(min(_split(out, spans).outside for out in outs)) * YEAR


def _capacity(book: Book, traded: Grid) -> float | None:
    """The account at which its worst trade is `LIQUIDITY` of its line's volume that day, shares
    growing with the account; a trade on a day with no volume recorded is not read."""
    legs = np.abs(np.diff(np.array(book.held), axis=0, prepend=0))
    day, line = np.nonzero((legs > 0) & (traded > 0))
    if not len(day):
        return None
    pounds = np.array(book.equity)[day] / 100
    most = float((pounds * float(LIQUIDITY) * traded[day, line] / legs[day, line]).min())
    return most if isfinite(most) else None


def cost_capacity(book: Book, closes: Grid, traded: Grid) -> float | None:
    """The account at which trades take all the mean daily gain of `book.returns` (after the
    book's own costs, none of them an impact model): each trade costs `IMPACT` times its line's
    daily volatility times the root of its share of the day's volume, times its notional. Cost
    grows as the root of the account, so the size goes as gain squared over volume. Nothing for a
    book with no gain; None where a trade has no volume recorded. The cash fund (last) is free."""
    legs = np.abs(np.diff(np.array(book.held), axis=0, prepend=0))[:, :-1]
    volume = traded[:, :-1]
    if ((legs > 0) & (volume <= 0)).any():
        return None
    day, line = np.nonzero(legs > 0)
    if not len(day):
        return None
    moves = np.diff(closes[:, :-1].astype(float), axis=0) / closes[:-1, :-1]
    sigma = moves.std(axis=0)
    pounds = np.array(book.equity)[day] / 100
    shares = legs[day, line]
    part = shares * closes[day, line] / 100 / pounds
    root = np.sqrt(shares / volume[day, line] / pounds)
    unit = float((part * sigma[line] * IMPACT * root).sum()) / len(book.equity)
    gain = float(np.mean(book.returns))
    if not (isfinite(unit) and isfinite(gain)):
        return None
    return 0.0 if gain <= 0 else (gain / unit) ** 2
