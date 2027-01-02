"""grid_adx_search - ONE FAMILY SEARCHED UNDER HIS ADX FILTER OVER ITS BUYS (RB-997).

The family buys only after a bar whose ADX stands over the filter's level (`cell.family`, the
rule book's family runner, so a batch floating point cannot call and retried one setting at a time
stays filtered); its sales and his three stops are unchanged. Trades and gains after costs are the
grid search's own (`grid_search.row`), no second engine. Each family setting by filter setting by
stop is one try, and the count is told; a setting floating point cannot call is counted and named,
never scored. Holding the line over the same days is said, with how many rows made more a year.
The setting, filter and stop that gained most on the trades bought and sold before the day two
thirds through the bars (RB-1207) are told on the trades bought from it, beside holding the line.
A bar of the sealed last year is refused by its day. A time frame may be named; one
the desk does not read, or with no bar to search, is refused by name."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import NamedTuple

from desk import bars as store
from desk.lines import Line
from desk.spans import EPOCH, SPANS
from lab import cell, grid_search, history_bars, search_waves, universe
from lab.grid_combo import PHASE_CAP
from lab.grid_search import WHOLE_RANGES, Priced, Trade, day_of
from lab.presets import STOP_BLOCKS

#: His filter settings: ADX lengths 7, 14 and 28 by levels 10, 15, 20 and 25 per cent.
FILTERS = tuple((n, level) for n in (7, 14, 28) for level in (10, 15, 20, 25))


class Row(NamedTuple):
    """One family setting under one filter setting and one stop, as the grid search scores it."""

    filter: tuple[int, int]
    setting: tuple[int, ...]
    stop: str
    trades: tuple[Trade, ...]
    gain: float | None
    yearly: float | None
    fall: float | None
    sharpe: float | None
    refused: str = ""


class Searched(NamedTuple):
    """Every row in the order tried, how many tries, and how many floating point refused."""

    rows: tuple[Row, ...]
    tried: int
    refused: int


def search(
    family: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    filters: Sequence[tuple[int, int]],
) -> Searched:
    """Each setting of the family under each filter setting and each of his stops."""
    grid_search.refuse_sealed(bars)
    rows = tuple(
        Row(adx, *grid_search.row(tuple(setting), stop.value, decided, bars))
        for adx in filters
        for setting, stops in zip(settings, cell.family(family, bars, settings, adx), strict=True)
        for stop, decided in stops.items()
    )
    return Searched(rows, len(rows), sum(1 for r in rows if r.refused))


def spaced(whole: Sequence[tuple[int, ...]], filters: int) -> tuple[tuple[int, ...], ...]:
    """The family's whole range, evenly spaced so every try fits the phase budget."""
    room = PHASE_CAP // (filters * len(STOP_BLOCKS))
    return tuple(whole[:: -(-len(whole) // room)])


def later_told(
    family: str,
    bars: Sequence[Priced],
    settings: Sequence[tuple[int, ...]],
    filters: Sequence[tuple[int, int]],
) -> str:
    """The row that gained most on the trades bought and sold before the cut, chosen from those
    bars alone, what it made on the trades bought from then on, and what holding made."""
    at = len(bars) * 2 // 3
    cut = day_of(bars[at])
    early = tuple(bar for bar in bars if day_of(bar) < cut)
    rows = search(family, early, settings, filters).rows if early else ()
    traded = [r for r in rows if any(sold is not None for _, sold, _, _ in r.trades)]
    if not traded:
        unknown = sum(bool(r.refused) for r in rows)
        refused = f" Floating point refused {unknown} tries, not known." if unknown else ""
        return f"No row traded on the days before {cut}: none is named.{refused}"
    best = max(traded, key=lambda r: r.gain or 0.0)
    chosen = (
        f"Best row, chosen on the days before {cut}: ADX {best.filter[0]} over {best.filter[1]}%, "
        f"setting {best.setting}, under the {best.stop} stop."
    )
    stops = cell.family(family, bars, [best.setting], best.filter)[0]
    decided = next(made for stop, made in stops.items() if stop.value == best.stop)
    if isinstance(decided, str):
        return f"{chosen} From {cut} it could not be told: {decided}"
    trades = grid_search.trades_of(decided, [bar.open for bar in bars])
    later = [t for t in trades if day_of(bars[t[0]]) >= cut]
    made = float((grid_search.daily_gains(later, bars) + 1).prod()) - 1
    held = float(bars[-1].close) / float(bars[len(early)].open) * (1 - grid_search.LEG) ** 2 - 1
    unsold = sum(t[1] is None for t in later)
    still = f" Trades still open, not counted: {unsold}." if unsold else ""
    for t in trades:
        if day_of(bars[t[0]]) < cut and (t[1] is None or day_of(bars[t[1]]) >= cut):
            whole = float((grid_search.daily_gains([t], bars) + 1).prod()) - 1
            outcome = "is not yet sold" if t[1] is None else f"made {whole:.1%}"
            bought = day_of(bars[t[0]])
            still += f" In neither figure: the trade bought {bought}, which {outcome}."
    return f"{chosen} From {cut} it made {made:.1%}; holding the line made {held:.1%}.{still}"


def frame_bars(home: Path, line: Line, frame: str) -> Sequence[Priced]:
    """The line's bars of the frame, none unfinished when the sealed year opens."""
    if frame not in history_bars.READS:
        raise ValueError(f"{frame!r} is no frame the desk reads: {', '.join(history_bars.READS)}")
    path = history_bars.database(home)
    if frame == store.DAILY:
        return history_bars.Daily(path, sealed=True)(line)
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    last = sealed - timedelta(seconds=SPANS[frame].seconds)
    read = store.timed(path, line, frame, EPOCH, sealed)
    if not (bars := tuple(b for b in read if b.start <= last)):
        raise ValueError(f"{line.symbol}: the store holds no {frame} bar before the sealed year")
    return bars


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_adx_search ema_cross VUSA`: the family's range spaced to budget,
    under each of his filter settings over the line's sealed daily bars; a row a line of a file.
    `... VUSA 4h` searches that frame's bars, its file named with the frame."""
    family, symbol, *frame = argv
    home = Path(env["KESTREL2_DATA"])
    listed = (*universe.UNIVERSE, *universe.WATCHLIST)
    named = [each for each in listed if each.symbol == symbol]
    if not named:
        raise ValueError(f"{symbol}: not on the research list or among his held lines")
    line = named[0]
    bars = frame_bars(home, line, *(frame or [store.DAILY]))
    settings = spaced(WHOLE_RANGES[family], len(FILTERS))
    found = search(family, bars, settings, FILTERS)
    file = home / "grid_adx_search" / ("-".join((family, line.venue, symbol, *frame)) + ".jsonl")
    file.parent.mkdir(exist_ok=True)
    file.write_text(
        "".join(json.dumps([*r[:3], len(r.trades), *r[4:]]) + "\n" for r in found.rows),
        encoding="utf-8",
    )
    whole = len(WHOLE_RANGES[family])
    held = search_waves.holding(bars)
    beat = sum(r.yearly is not None and r.yearly > held for r in found.rows)
    sys.stdout.write(
        f"{found.tried} tries: {len(settings)} of {whole} settings, spaced evenly, by "
        f"{len(FILTERS)} filter settings by {len(STOP_BLOCKS)} stops; {found.refused} "
        f"refused by floating point, named in {file}\n"
        f"holding the line {held:.1%} a year; {beat} of {len(found.rows)} rows beat it\n"
        f"{later_told(family, bars, settings, FILTERS)}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
