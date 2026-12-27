"""grid_adx_search - ONE FAMILY SEARCHED UNDER HIS TREND-STRENGTH FILTER OVER ITS BUYS (RB-997).

The family may buy only after a bar whose average directional index stands over the filter's
level (`grid_adx.held`); its sales and his three stops (`presets.STOP_BLOCKS`) are left as they
are. Trades and gains after costs come from the search's own rows (`grid_search`), and every
family setting by filter setting by stop is one try. A bar of the sealed last year is refused by
its day, and a setting floating point cannot call is named in its rows, never scored."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from desk.store import Bar
from lab import cell, grid, grid_adx, grid_search
from lab.grid_search import Trade
from lab.presets import STOP_BLOCKS, Overlay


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


def _rules(
    family: str, p: grid.Prices, settings: Sequence[tuple[int, ...]]
) -> list[tuple[grid.Bools, grid.Bools] | str]:
    """Each setting's buy and stay answers, or why floating point could not call it."""
    try:
        enter, stay = cell.FAMILIES[family](p, settings)
    except grid.TooClose as fault:
        if len(settings) > 1:
            return [rule for one in settings for rule in _rules(family, p, [one])]
        return [str(fault)]
    return [(enter[n], stay[n]) for n in range(len(settings))]


def _filtered(
    rule: tuple[grid.Bools, grid.Bools], kept: grid.Bools, p: grid.Prices, stop: Overlay
) -> cell.Decided:
    """One setting's trades under one stop, its buys kept only on the filter's days."""
    return cell._stopped((rule[0] & kept, rule[1]), p, stop)


def search(
    family: str,
    bars: Sequence[Bar],
    settings: Sequence[tuple[int, ...]],
    filters: Sequence[tuple[int, int]],
) -> Searched:
    """Every family setting by filter setting by stop, the family's buys kept only after a bar
    whose ADX is over the filter's level; its sales and stops untouched."""
    grid_search.refuse_sealed(bars)
    p = grid.prices(bars)
    strong = grid_adx.held(p.high, p.low, filters)
    rows = []
    for setting, rule in zip(settings, _rules(family, p, settings), strict=True):
        for over, kept in zip(filters, strong, strict=True):
            for stop in STOP_BLOCKS:
                decided = rule if isinstance(rule, str) else _filtered(rule, kept, p, stop)
                made = grid_search._row(tuple(setting), stop.value, decided, bars)
                rows.append(Row(made.setting, over, *made[1:]))
    return Searched(tuple(rows), len(rows))
