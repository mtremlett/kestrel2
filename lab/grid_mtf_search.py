"""His forty-two hourly pairs searched over one line, after costs (RB-830)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import NamedTuple

from desk.spans import Timed
from lab import grid_mtf, history_bars
from lab.grid_search import LEG, Trade, trades_of


class Row(NamedTuple):
    """One pair: its trades (open one marked at last close), what a pound became less one."""

    pair: grid_mtf.Pair
    trades: tuple[Trade, ...]
    gain: float


class Searched(NamedTuple):
    """A row for each pair in their written order, and how many pairs were tried."""

    rows: tuple[Row, ...]
    tried: int


def _decided(buy: grid_mtf.Bools, sell: grid_mtf.Bools, lag: int) -> list[tuple[int, int | None]]:
    """(deciding hour of the buy, of the sell). A daily rule is known the hour before `at`; an
    hourly one, read from the hour's own close, decides at `at`, so its fill is the next open."""
    out: list[tuple[int, int | None]] = []
    inside = False
    for at in range(len(buy)):
        if sell[at]:
            if inside:
                out[-1] = (out[-1][0], at)
            inside = False
        elif not inside and buy[at] and (at == 0 or not buy[at - 1]):
            out.append((at - lag, None))
            inside = True
    return out


def search(hours: Sequence[Timed], days: Sequence[date], daily_close: Sequence[float]) -> Searched:
    """Each pair's trades at the open of the hour after the deciding one, both legs paying `LEG`."""
    if len(days) != len(daily_close):
        raise ValueError(f"{len(days)} days but {len(daily_close)} daily closes")
    if sealed := [bar.start.date() for bar in hours if bar.start.date() > history_bars.SEALED_TO]:
        raise ValueError(f"{sealed[0]}: sealed last year, after {history_bars.SEALED_TO}")
    opens, last = [bar.open for bar in hours], hours[-1].close
    made = grid_mtf.signals(hours, days, daily_close)
    rows = []
    for pair in grid_mtf.PAIRS:
        trades = trades_of(_decided(*made[pair], 0 if pair[0].startswith("strength") else 1), opens)
        grown = 1.0
        for _, sold, paid, got in trades:
            grown *= (1 - LEG) ** 2 * float((last if sold is None or got is None else got) / paid)
        rows.append(Row(pair, trades, grown - 1))
    return Searched(tuple(rows), len(rows))
