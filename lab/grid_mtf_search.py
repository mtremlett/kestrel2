"""grid_mtf_search - HIS FORTY-TWO HOURLY PAIRINGS TRIED ON ONE LINE, AFTER COSTS (RB-830).

Each pairing (`grid_mtf.PAIRS`) is walked over the line's hourly bars: out of the market, a buy
answer on an hour buys at the next hour's open; in it, a sell answer sells at the next hour's open
(a sell wins an hour that also buys). Every leg pays the desk's one leg cost (`grid_search.LEG`).
A trade still open at the last hour is marked at that hour's close, paying both legs. A decision
on the last hour is never made. The daily parts read only the day before (`grid_mtf.signals`)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.spans import Timed
from lab import grid_mtf
from lab.grid_search import LEG


class Tried(NamedTuple):
    """One pairing's trades, and what a pound became, less one, before and after costs."""

    trades: int
    gross: float
    gain: float


def _walk(
    buy: NDArray[np.bool_], sell: NDArray[np.bool_], opens: NDArray[np.float64], last: float
) -> Tried:
    """The trades of one pairing on one line, each priced at the next hour's open."""
    gross, net, count, entry = 1.0, 1.0, 0, 0.0
    inside = False
    for at in range(len(opens) - 1):
        if inside and sell[at]:
            ratio = opens[at + 1] / entry
            gross, net, inside = gross * ratio, net * ratio * (1 - LEG) ** 2, False
        elif not inside and buy[at] and not sell[at]:
            entry, inside, count = opens[at + 1], True, count + 1
    if inside:
        ratio = last / entry
        gross, net = gross * ratio, net * ratio * (1 - LEG) ** 2
    return Tried(count, gross - 1, net - 1 if count else 0.0)


def search(
    hours: Sequence[Timed], days: Sequence[date], daily_close: Sequence[float]
) -> dict[grid_mtf.Pair, Tried]:
    """Every one of his pairings tried on the line's hourly bars, each with its trades and its
    gain before and after costs."""
    if not hours:
        raise ValueError("no hourly bars to try the pairings on")
    opens = np.array([float(bar.open) for bar in hours])
    last = float(hours[-1].close)
    return {
        pair: _walk(buy, sell, opens, last)
        for pair, (buy, sell) in grid_mtf.signals(hours, days, daily_close).items()
    }
