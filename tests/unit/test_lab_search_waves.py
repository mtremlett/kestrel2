"""RB-1114: the search goes in waves, a whole neighbourhood of settings a line, one family first."""

from datetime import date
from decimal import Decimal

import pytest

from desk import orders
from lab import cell, grid_search, plateau, rung, search_waves, universe

EMA = "price_vs_ema_vs_time"


@pytest.mark.parametrize("family", search_waves.GRIDS)
def test_every_familys_neighbourhood_can_show_a_plateau_inside_his_ranges(family: str) -> None:
    """Were every setting to pass, one would stand on a plateau, z-score, RSI mean reversion and EMA
    pullback too; and no value leaves the family's own range."""
    grid = search_waves.GRIDS[family]
    marks: dict[plateau.Setting, rung.Verdict] = {}
    for setting in search_waves.settings(family):
        named = cell.Cell(EMA, universe.UNIVERSE[0], date.min, date.max)
        object.__setattr__(named, "strategy", f"{family}{setting}")
        key = cell.Key(named, "waves", "waves")
        marks[setting] = rung.Verdict(key, orders.BROKER, (), Decimal(3), rung.Answer.PASS, ())
    assert plateau.choose(grid, marks).passed
    his = list(zip(*grid_search.WHOLE_RANGES[family], strict=True))
    for values in grid:  #: two averages of one grid, a fast and a slow, share one range
        alike = [n for each in range(len(grid)) if grid[each] == values for n in his[each]]
        assert min(alike) <= values[0]
        assert values[-1] <= max(alike)


def test_the_first_wave_is_price_against_the_ema_and_every_family_has_one() -> None:
    assert next(iter(search_waves.GRIDS)) == EMA
    assert set(search_waves.GRIDS) == set(grid_search.WHOLE_RANGES)
    assert (5, 6) in search_waves.settings("ema_cross")
    assert (6, 5) not in search_waves.settings("ema_cross")
