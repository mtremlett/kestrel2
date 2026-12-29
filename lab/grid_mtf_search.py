"""His forty-two hourly pairs searched over one line, after costs (RB-830)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import NamedTuple

from desk import bars as store
from desk.spans import EPOCH, Timed
from lab import grid_mtf, history_bars, universe
from lab.grid_search import LEG, Trade, day_of, trades_of


class Row(NamedTuple):
    """One pair: its trades (open one marked at last close), what a pound became less one,
    and the same from the trades bought before the `cut` day and from it on."""

    pair: grid_mtf.Pair
    trades: tuple[Trade, ...]
    gain: float
    earlier: float
    later: float


class Searched(NamedTuple):
    """A row for each pair in their written order, how many pairs were tried, and the middle
    day of the hours, where their later half begins."""

    rows: tuple[Row, ...]
    tried: int
    cut: date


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
    traded = sorted({day_of(bar) for bar in hours})
    cut = traded[len(traded) // 2]
    rows = []
    for pair in grid_mtf.PAIRS:
        trades = trades_of(_decided(*made[pair], 0 if pair[0].startswith("strength") else 1), opens)
        earlier = later = 1.0
        for bought, sold, paid, got in trades:
            made_of = (1 - LEG) ** 2 * float((last if sold is None or got is None else got) / paid)
            if day_of(hours[bought]) < cut:
                earlier *= made_of
            else:
                later *= made_of
        rows.append(Row(pair, trades, earlier * later - 1, earlier - 1, later - 1))
    return Searched(tuple(rows), len(rows), cut)


def _best_said(found: Searched, hours: Sequence[Timed]) -> str:
    """The pair best on the earlier half, its later half, and holding the line over that half."""
    bought = [row for row in found.rows if any(day_of(hours[t[0]]) < found.cut for t in row.trades)]
    if not bought:
        return f"No pair bought before {found.cut}, so none can be called best."
    best = max(bought, key=lambda row: row.earlier)
    later = [bar for bar in hours if day_of(bar) >= found.cut]
    held = (1 - LEG) ** 2 * float(later[-1].close / later[0].open) - 1
    return (
        f"Best pair, chosen on the earlier half (before {found.cut}): {' with '.join(best.pair)}. "
        f"On the later half it made {best.later:.1%}; holding the line made {held:.1%}, "
        "after the same costs."
    )


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_mtf_search VUSA`: the forty-two pairs over the line's hours and its daily
    closes as traded, none after `SEALED_TO`, every pair's trades and gain in one file."""
    (symbol,) = argv
    named = [each for each in universe.UNIVERSE if each.symbol == symbol]
    if not named:
        raise ValueError(f"{symbol}: not on the research list")
    home, line = Path(env["KESTREL2_DATA"]), named[0]
    path = history_bars.database(home)
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    hours = store.timed(path, line, "1h", EPOCH, sealed)
    daily = history_bars.Daily(path, sealed=True).traded(line)
    if not hours or not daily:
        raise ValueError(f"{symbol}: {len(hours)} hours, {len(daily)} days before the sealed year")
    found = search(hours, [b.day for b in daily], [float(b.close) for b in daily])
    file = home / "grid_search" / f"hourly-pairs-{line.venue}-{symbol}.jsonl"
    file.parent.mkdir(exist_ok=True)
    kept = (
        row._asdict() | {"trades": len(row.trades), "cut": str(found.cut)} for row in found.rows
    )
    file.write_text("".join(json.dumps(row) + "\n" for row in kept), encoding="utf-8")
    sys.stdout.write(f"{found.tried} pairs tried to {daily[-1].day}, kept in {file}\n")
    sys.stdout.write(_best_said(found, hours) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
