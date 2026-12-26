"""ticker_page - ONE PAGE OF A TICKER'S BEST SETTINGS BY YEARLY RETURN AFTER COSTS (RB-912).

His 26 Dec question, "how can i see the results?": the search (`grid_search`) keeps every row,
and this page reads those rows without running anything again. It names the top settings by
yearly return, each beside its worst fall, trades, share of days held, what holding the line
over the same days gave a year after the same costs, and the tries it is the best of."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from desk.store import Bar
from lab.grid_search import LEG, Searched
from lab.worlds import YEAR


class Best(NamedTuple):
    """One setting under one stop, as the page shows it."""

    setting: tuple[int, ...]
    stop: str
    yearly: float
    fall: float
    trades: int  #: closed trades; one still open at the last bar is not counted
    held: float  #: the share of the days it was in the market
    holding: float  #: holding the line over the same days, a year, after the same costs
    tries: int  #: the rows it is the best of


def best(found: Searched, bars: Sequence[Bar], n: int) -> tuple[Best, ...]:
    """The n highest yearly returns of the search's rows, highest first; unfigured rows left out."""
    last = len(bars) - 1
    hold = float(bars[-1].close) / float(bars[0].open) * (1 - LEG) ** 2
    holding = hold ** (YEAR / len(bars)) - 1
    figured = [r for r in found.rows if r.yearly is not None and r.fall is not None]
    ranked = sorted(figured, key=lambda r: r.yearly or 0.0, reverse=True)[:n]
    return tuple(
        Best(
            r.setting,
            r.stop,
            r.yearly or 0.0,
            r.fall or 0.0,
            sum(1 for t in r.trades if t[1] is not None),
            sum((last if sold is None else sold) - bought for bought, sold, *_ in r.trades)
            / len(bars),
            holding,
            found.tried,
        )
        for r in ranked
    )


def page(family: str, symbol: str, top: Sequence[Best]) -> str:
    """The page's words: each figure, the tries, and that it was chosen on its own days."""
    lines = [f"{symbol}: best {family} settings by yearly return after costs"]
    lines.append("Each figure was chosen on its own days: none was tested on unseen years.")
    for i, b in enumerate(top, 1):
        lines.append(
            f"{i}. {b.setting} stop {b.stop}: {b.yearly:.1%} a year, worst fall {b.fall:.1%}, "
            f"{b.trades} trades, in the market {b.held:.0%} of days, holding the line "
            f"{b.holding:.1%} a year, best of {b.tries} tries"
        )
    return "\n".join(lines)
