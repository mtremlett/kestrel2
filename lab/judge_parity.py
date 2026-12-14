"""judge_parity - THE COMPARISON: one strategy's daily account made again in the desk's own engine
(the pretend broker, the one cost model) and set beside the ladder's one daily book, day by day.

The ladder's book says what shares it held each day; the desk's engine buys and sells exactly those,
fills them at that day's close (the bars carry the close as their open), charges each fill its own
cost model, rests a split's extra shares as shares given, and keeps a shut market's last close.
It says whether the two accounts agree to the penny on every day, or the first day that differs,
both figures, and how many days do. It mends neither account, and refuses nothing.

Where the two differ in kind, the desk's rule is named here, never bent: the desk keeps its costs
exact and publishes each leg's every charge to the penny, a half to the even penny, where the
ladder rounds each part of each trade half up (`DeskCosts` takes the desk's, so trades agree);
the ladder's own default costs (5 basis points and half a spread of 5, a pound least) are not the
desk's schedule, so `DeskCosts` prices a trade by the desk's. Pound lines, London, no stamp duty."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
from numpy.typing import NDArray

from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Leg, Order, Sale, charges, pennies
from desk.store import Bar
from lab import judge_book

_START = date(2026, 1, 5)
_STOP = Decimal("0.001")  #: far under any close: the stop rests and is never reached
_PRICED_AS = Line("LSE", "LSE", "GBP", 1)


class DeskCosts(judge_book.Costs):
    """The ladder's costs priced by the desk's one cost model, a pound line on London."""

    def of(self, traded: int) -> int:
        """The pence the desk charges for a trade of `traded` pence, rounded once."""
        paid = charges(_PRICED_AS, Leg.BUY, 1, Decimal(traded) / 100, Decimal(1)).published()
        return int(paid.total * 100)


@dataclass(frozen=True)
class Difference:
    """A day the two accounts differ, and each one's equity in pence."""

    day: int
    ladder: int
    desk: int


@dataclass(frozen=True)
class Parity:
    """How many days were compared, how many differ, and the first that does."""

    days: int
    differing: int
    first: Difference | None

    @property
    def agrees(self) -> bool:
        """Whether every day agrees to the penny."""
        return self.differing == 0


def _lines(closes: NDArray[np.int64], sat: NDArray[np.bool_]) -> dict[Line, list[Bar]]:
    """Each line's bars, only for the days its market sat, open = close."""
    out: dict[Line, list[Bar]] = {}
    for i in range(closes.shape[1]):
        line = Line(f"L{i}", "LSE", "GBP", 1)
        prices = [(d, Decimal(int(closes[d, i])) / 100) for d in range(len(closes)) if sat[d, i]]
        out[line] = [Bar(_START + timedelta(d), p, p, p, p, 0) for d, p in prices]
    return out


def _desk(
    closes: NDArray[np.int64],
    held: tuple[tuple[int, ...], ...],
    splits: NDArray[np.int64],
    sat: NDArray[np.bool_],
    capital: int,
    charged: bool,
) -> list[int]:
    """The account in the desk's engine buying and selling the shares the ladder held each day."""
    archive = _lines(closes, sat)
    lines, broker = list(archive), Pretend(archive, {})
    cash, have, last, equity = (
        Decimal(capital) / 100,
        [0] * len(lines),
        [Decimal(0)] * len(lines),
        [],
    )
    for d in range(len(closes)):
        broker.open(_START + timedelta(d))
        for i, line in enumerate(lines):
            if not sat[d, i]:
                continue
            last[i], before = Decimal(int(closes[d, i])) / 100, len(broker.fills())
            if splits[d, i] > 1 and have[i]:
                broker.inject(line.symbol, have[i] * (int(splits[d, i]) - 1))
                have[i] *= int(splits[d, i])
            more, order = (
                held[d][i] - have[i],
                f"{_START + timedelta(d):%Y%m%d}-parity-{line.symbol}",
            )
            if more:
                broker.place(
                    Order(
                        order, line, more, last[i], Decimal(1), _STOP, session=_START + timedelta(d)
                    )
                    if more > 0
                    else Sale(order, line, -more, _START + timedelta(d))
                )
            for fill in broker.fills()[before:]:
                leg = Leg.BUY if fill.quantity > 0 else Leg.SALE
                cost = (
                    charges(line, leg, abs(fill.quantity), fill.price, Decimal(1)).published().total
                )
                cash -= fill.quantity * fill.price + (cost if charged else 0)
                have[i] += fill.quantity
        equity.append(
            int(pennies(cash + sum(h * p for h, p in zip(have, last, strict=True))) * 100)
        )
    return equity


def compare(
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    capital: int,
    costs: judge_book.Costs,
    open_: NDArray[np.bool_] | None = None,
    splits: NDArray[np.int64] | None = None,
    desk_charged: bool = True,
) -> Parity:
    """The ladder's book of `weights` over `closes` (pence a line, a day a row) at `costs`, set
    beside the desk's engine buying and selling the same shares, each charge of the desk's model
    unless `desk_charged` is False; the days that differ, the first with both figures."""
    sat = np.ones(closes.shape, dtype=np.bool_) if open_ is None else open_
    split = np.ones(closes.shape, dtype=np.int64) if splits is None else splits
    book = judge_book.run(closes, weights, capital, costs, open_=sat, splits=split)
    desk = _desk(closes, book.held, split, sat, capital, desk_charged)
    gone = [
        Difference(d, a, b)
        for d, (a, b) in enumerate(zip(book.equity, desk, strict=True))
        if a != b
    ]
    return Parity(len(desk), len(gone), gone[0] if gone else None)
