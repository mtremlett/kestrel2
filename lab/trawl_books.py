"""trawl_books - a trawl winner's daily book: its own trades held on its line's stored closes."""

from __future__ import annotations

from datetime import date

import numpy as np
from numpy.typing import NDArray

from lab import judge, judge_board_crash, judge_book, judge_crash
from lab.cell import Trade
from lab.judge_planted import PlantedMarket


def market(
    days: tuple[date, ...], closes: NDArray[np.int64], trades: tuple[Trade, ...]
) -> tuple[PlantedMarket, list[judge_crash.Crash]]:
    """The whole stake held at each close from a trade's buy up to, not including, its sale (an
    open trade to the last day), every cost paid by the one book, and the named crashes on the
    same days. A trade dated outside `days` is refused, naming the date."""
    place = {day: i for i, day in enumerate(days)}
    held = np.zeros(len(days), dtype=np.int64)
    for trade in trades:
        for day in (trade.bought, trade.sold):
            if day is not None and day not in place:
                raise ValueError(f"a trade dated {day} is not one of the line's days")
        end = len(days) if trade.sold is None else place[trade.sold]
        held[place[trade.bought] : end] = judge_book.TAKEN
    weights, prices = held[:, None], closes[:, None]
    book = judge_book.run(prices, weights, judge.CAPITAL, judge_book.Costs())
    return PlantedMarket(prices, weights, book), judge_board_crash.named(days)
