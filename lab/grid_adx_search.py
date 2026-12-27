"""grid_adx_search - ONE FAMILY SEARCHED UNDER HIS TREND-STRENGTH FILTER OVER ITS BUYS (RB-997).

The family may buy only after a bar whose average directional index stands over the filter's
level (`cell.family`'s `adx`); its sales and his three stops (`presets.STOP_BLOCKS`) are left as
they are. Trades and gains after costs come from the search's own rows (`grid_search`), and every
family setting by filter setting by stop is one try. A bar of the sealed last year is refused by
its day, and a setting floating point cannot call is named in its rows, never scored."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from desk.store import Bar
from lab import cell, grid_search
from lab.grid_search import Trade
from lab.presets import STOP_BLOCKS


class Row(NamedTuple):
    """One family setting under one filter setting and one stop; `refused` names why unscored."""

    setting: tuple[int, ...]
    filter: tuple[int, int]  #: the ADX's length and its level in per cent
    stop: str
    trades: tuple[Trade, ...]
    gain: float | None
    yearly: float | None
    fall: float | None
    sharpe: float | None
    refused: str = ""


class Searched(NamedTuple):
    """Every row, in the order tried, and how many tries there were."""

    rows: tuple[Row, ...]
    tried: int


def search(
    family: str,
    bars: Sequence[Bar],
    settings: Sequence[tuple[int, ...]],
    filters: Sequence[tuple[int, int]],
) -> Searched:
    """Every filter setting by family setting by stop, the family's buys kept only after a bar
    whose ADX is over the filter's level; its sales and stops untouched."""
    grid_search.refuse_sealed(bars)
    rows = []
    for over in filters:
        for setting, stops in zip(settings, cell.family(family, bars, settings, over), strict=True):
            for stop in STOP_BLOCKS:
                made = grid_search._row(tuple(setting), stop.value, stops[stop], bars)
                rows.append(Row(made.setting, over, *made[1:]))
    return Searched(tuple(rows), len(rows))
