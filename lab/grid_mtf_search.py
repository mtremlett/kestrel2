"""His forty-two hourly pairs searched on one line under his three stops, after costs (RB-830)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np

from desk import bars as store
from desk.spans import EPOCH, Timed
from lab import cell, grid_mtf, history_bars, ticker_page, universe
from lab.grid_search import LEG, Trade, day_of, trades_of
from lab.presets import STOP_BLOCKS, Overlay


class Row(NamedTuple):
    """One pair under one stop: its trades (open one marked at last close), what a pound became
    less one, and the same before the `cut` day and from it on, a trade held across it parted at
    the last close before. Where it
    could not be worked out, `refused` says why and the gains are None."""

    pair: grid_mtf.Pair
    stop: str
    trades: tuple[Trade, ...]
    gain: float | None
    earlier: float | None
    later: float | None
    refused: str = ""


class Searched(NamedTuple):
    """A row for each pair and stop, pairs in their written order, how many were tried, and the
    middle day of the hours, where their later half begins."""

    rows: tuple[Row, ...]
    tried: int
    cut: date


def _decided(
    made: Sequence[tuple[grid_mtf.Bools, grid_mtf.Bools, int]], hours: Sequence[Timed]
) -> list[dict[Overlay, cell.Decided]]:
    """The deciding hours of each (buy, sell, lag) under each stop, or why they could not be
    called. A buy is a turn to true with no sell that hour; the stop or the sell takes it out. A
    daily rule is known `lag` hours before the hour its stop is set and walked from, that hour's
    close; an hourly one, read from the hour's own close, lags none, so its fill is the next
    open."""
    rules = [(buy & ~np.r_[False, buy[:-1]] & ~sell, ~sell) for buy, sell, _ in made]
    return [
        {
            stop: held if isinstance(held, str) else [(b - lag, s) for b, s in held]
            for stop, held in by_stop.items()
        }
        for (_, _, lag), by_stop in zip(made, cell.under_stops(hours, rules), strict=True)
    ]


def _row(
    pair: grid_mtf.Pair, stop: str, trades: tuple[Trade, ...], hours: Sequence[Timed], cut: date
) -> Row:
    """The pair's trades under the stop with what a pound became, each side of the `cut` day."""
    earlier = later = 1.0
    for bought, sold, paid, got in trades:
        out = hours[-1].close if sold is None or got is None else got
        if day_of(hours[bought]) >= cut:
            later *= (1 - LEG) ** 2 * float(out / paid)
        elif sold is not None and day_of(hours[sold]) < cut:
            earlier *= (1 - LEG) ** 2 * float(out / paid)
        else:  # held across the cut: the earlier half sees no price from the later one
            mark = next(bar.close for bar in reversed(hours) if day_of(bar) < cut)
            earlier *= (1 - LEG) * float(mark / paid)
            later *= (1 - LEG) * float(out / mark)
    return Row(pair, stop, trades, earlier * later - 1, earlier - 1, later - 1)


def search(hours: Sequence[Timed], days: Sequence[date], daily_close: Sequence[float]) -> Searched:
    """Each pair's trades under each of his stops, at the open of the hour after the deciding one,
    both legs paying `LEG`."""
    if len(days) != len(daily_close):
        raise ValueError(f"{len(days)} days but {len(daily_close)} daily closes")
    if sealed := [bar.start.date() for bar in hours if bar.start.date() > history_bars.SEALED_TO]:
        raise ValueError(f"{sealed[0]}: sealed last year, after {history_bars.SEALED_TO}")
    opens = [bar.open for bar in hours]
    made = grid_mtf.signals(hours, days, daily_close)
    traded = sorted({day_of(bar) for bar in hours})
    cut = traded[len(traded) // 2]
    lags = [0 if pair[0].startswith("strength") else 1 for pair in grid_mtf.PAIRS]
    asked = [(*made[pair], lag) for pair, lag in zip(grid_mtf.PAIRS, lags, strict=True)]
    rows = []
    for pair, by_stop in zip(grid_mtf.PAIRS, _decided(asked, hours), strict=True):
        for stop, decided in by_stop.items():
            if isinstance(decided, str):
                rows.append(Row(pair, stop.value, (), None, None, None, decided))
                continue
            rows.append(_row(pair, stop.value, trades_of(decided, opens), hours, cut))
    return Searched(tuple(rows), len(rows), cut)


def _best_said(found: Searched, hours: Sequence[Timed]) -> str:
    """The pair and stop best on the earlier half, its later half, and holding the line over that
    half; tries that could not be called are counted, never taken as having bought nothing."""
    refused = [row for row in found.rows if row.refused]
    unread = (
        f" {len(refused)} tries could not be called, the first: {refused[0].refused}."
        if refused
        else ""
    )
    bought = [
        (row.earlier, row)
        for row in found.rows
        if row.earlier is not None and any(day_of(hours[t[0]]) < found.cut for t in row.trades)
    ]
    if not bought:
        return f"No pair bought before {found.cut}, so none can be called best.{unread}"
    best = max(bought, key=lambda each: each[0])[1]
    later = [bar for bar in hours if day_of(bar) >= found.cut]
    held = (1 - LEG) ** 2 * float(later[-1].close / later[0].open) - 1
    return (
        f"Best pair, chosen on the earlier half (before {found.cut}): {' with '.join(best.pair)}, "
        f"under the {best.stop} stop. On the later half it made {best.later:.1%}; holding the line "
        f"made {held:.1%}, after the same costs.{unread}"
    )


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_mtf_search VUSA`: the forty-two pairs under his three stops over the
    line's hours and its daily closes as traded, none after `SEALED_TO`, every try in one file.
    A listed or watched symbol keeps its own market; any other name is read as a ticker page's."""
    (symbol,) = argv
    listed = (*universe.UNIVERSE, *universe.WATCHLIST)
    named = [each for each in listed if each.symbol == symbol]
    line = named[0] if named else ticker_page.find(symbol)
    home = Path(env["KESTREL2_DATA"])
    path = history_bars.database(home)
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    hours = store.timed(path, line, "1h", EPOCH, sealed)
    daily = history_bars.Daily(path, sealed=True).traded(line)
    if not hours or not daily:
        raise ValueError(f"{symbol}: {len(hours)} hours, {len(daily)} days before the sealed year")
    found = search(hours, [b.day for b in daily], [float(b.close) for b in daily])
    file = home / "grid_search" / f"hourly-pairs-{line.venue}-{line.symbol}.jsonl"
    file.parent.mkdir(exist_ok=True)
    kept = (
        row._asdict() | {"trades": len(row.trades), "cut": str(found.cut)} for row in found.rows
    )
    file.write_text("".join(json.dumps(row) + "\n" for row in kept), encoding="utf-8")
    sys.stdout.write(
        f"{found.tried} tries ({len(grid_mtf.PAIRS)} pairs under {len(STOP_BLOCKS)} stops) "
        f"to {daily[-1].day}, kept in {file}\n"
    )
    sys.stdout.write(_best_said(found, hours) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
