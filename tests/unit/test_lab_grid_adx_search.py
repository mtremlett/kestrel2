"""His ADX filter over one family's buys: the family buys only once the trend is strong."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import cell, grid, grid_adx_search, history_bars
from lab.block_trend import AdxOver
from lab.grid_combo import PHASE_CAP
from lab.grid_search import WHOLE_RANGES
from lab.presets import STOP_BLOCKS

START = date(2020, 1, 6)


def _bars() -> tuple[Bar, ...]:
    """Sixty days closing 100 and 101 by turns, then sixty rising by one; high and low one off."""
    closes = [100 + n % 2 for n in range(60)] + [101 + n for n in range(1, 61)]
    days = [START + timedelta(n) for n in range(len(closes))]
    return tuple(
        Bar(day, Decimal(c), Decimal(c + 1), Decimal(c - 1), Decimal(c), 1000)
        for day, c in zip(days, closes, strict=True)
    )


def test_a_family_under_the_adx_filter_buys_only_once_the_trend_is_strong() -> None:
    bars = _bars()
    family = "price_vs_ema_vs_time"
    alone = cell.family(family, bars, [(5,)])[0]
    assert any(
        not isinstance(d, str) and any(b < 60 for b, _ in d) for d in alone.values()
    ), "the planted line no longer makes the family buy in its choppy days"
    adx = AdxOver(14, 25)
    strong = [adx.see(bar, holding=False) for bar in bars]
    enter = cell.FAMILIES[family](grid.prices(bars), [(5,)])[0][0]
    first = next(n for n in range(len(bars)) if strong[n] and enter[n])

    got = grid_adx_search.search(family, bars, [(5,)], [(14, 25)])
    assert got.tried == 3 == len(got.rows) == len(STOP_BLOCKS)
    assert {row.stop for row in got.rows} == {stop.value for stop in STOP_BLOCKS}
    for row in got.rows:
        assert row.setting == (5,) and row.filter == (14, 25)
        assert row.trades, f"no trade under the {row.stop} stop once the trend was strong"
        assert all(bought > 60 for bought, *_ in row.trades), row
        assert row.trades[0][0] == first + 1, row

    sealed = (*bars, replace(bars[-1], day=history_bars.SEALED_TO + timedelta(1)))
    with pytest.raises(ValueError, match=str(history_bars.SEALED_TO + timedelta(1))):
        grid_adx_search.search(family, sealed, [(5,)], [(14, 25)])

    whole = WHOLE_RANGES["ema_cross"]
    picked = grid_adx_search.spaced(whole, len(grid_adx_search.FILTERS))
    tries = len(grid_adx_search.FILTERS) * len(STOP_BLOCKS)
    assert picked[0] == whole[0] and PHASE_CAP / 2 < len(picked) * tries <= PHASE_CAP
