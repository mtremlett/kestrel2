"""grid_adx_search - ONE FAMILY SEARCHED UNDER HIS ADX FILTER OVER ITS BUYS (RB-997).

The family buys only after a bar whose ADX stands over the filter's level (`cell.family`, the
rule book's family runner, so a batch floating point cannot call and retried one setting at a time
stays filtered); its sales and his three stops are unchanged. Trades and gains after costs are the
grid search's own (`grid_search.row`), no second engine. Each family setting by filter setting by
stop is one try, and the count is told; a setting floating point cannot call is counted and named,
never scored. A bar of the sealed last year is refused by its day."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from desk.store import Bar
from lab import cell, grid_search, history_bars, universe
from lab.grid_combo import PHASE_CAP
from lab.grid_search import WHOLE_RANGES, Trade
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
    bars: Sequence[Bar],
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


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_adx_search ema_cross VUSA`: the family's range spaced to budget,
    under each of his filter settings over the line's sealed daily bars; a row a line of a file."""
    family, symbol = argv
    home = Path(env["KESTREL2_DATA"])
    line = {each.symbol: each for each in universe.UNIVERSE}[symbol]
    bars = history_bars.Daily(history_bars.database(home), sealed=True)(line)
    if sealed := [b for b in bars if b.day > history_bars.SEALED_TO]:
        raise ValueError(f"{sealed[0].day}: the store gave a bar of the sealed year")
    settings = spaced(WHOLE_RANGES[family], len(FILTERS))
    found = search(family, bars, settings, FILTERS)
    file = home / "grid_adx_search" / f"{family}-{line.venue}-{symbol}.jsonl"
    file.parent.mkdir(exist_ok=True)
    file.write_text(
        "".join(json.dumps([*r[:3], len(r.trades), *r[4:]]) + "\n" for r in found.rows),
        encoding="utf-8",
    )
    whole = len(WHOLE_RANGES[family])
    sys.stdout.write(
        f"{found.tried} tries: {len(settings)} of {whole} settings, spaced evenly, by "
        f"{len(FILTERS)} filter settings by {len(STOP_BLOCKS)} stops; {found.refused} "
        f"refused by floating point, named in {file}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
