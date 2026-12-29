"""His forty-two hourly pairs searched over one line, after costs (RB-830)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from desk.spans import Timed
from lab import grid_mtf, history_bars
from lab.grid_mtf_search import Row, Searched
from lab.grid_search import LEG
from lab.presets import Overlay


def _session(day: date, close: float) -> list[Timed]:
    """Four hourly bars of one session, each at the day's close."""
    c = Decimal(str(close))
    return [
        Timed("1h", datetime(day.year, day.month, day.day, h, tzinfo=UTC), c, c, c, c, 1)
        for h in (15, 16, 17, 18)
    ]


def _line(first: date) -> tuple[list[Timed], list[date], list[float]]:
    """Sixty days rising by one from 100, then twenty falling by five."""
    closes = [100.0 + i for i in range(60)] + [159.0 - 5 * (i + 1) for i in range(20)]
    days = [first + timedelta(days=i) for i in range(len(closes))]
    hours = [bar for day, close in zip(days, closes, strict=True) for bar in _session(day, close)]
    return hours, days, closes


def _fixed(found: Searched) -> list[Row]:
    """The rows under his fixed stop, a pair each."""
    return [row for row in found.rows if row.stop == Overlay.FIXED.value]


def _turns(buy: grid_mtf.Bools, sell: grid_mtf.Bools, lag: int) -> object:
    """The deciding hours over a rising price, where no stop is ever hit."""
    from lab import grid, grid_mtf_search

    rising = [bar for n in (100, 101) for bar in _session(date(2024, 1, n - 99), float(n))]
    return grid_mtf_search._decided(buy, sell, lag, grid.prices(rising[: len(buy)]), Overlay.FIXED)


def test_the_forty_two_hourly_pairs_are_searched_on_a_line_after_costs_with_every_try_told() -> (
    None
):
    """A row a pair in the written order, costs on both legs, yesterday's daily figures only."""
    from lab import grid_mtf_search

    hours, days, closes = _line(date(2024, 1, 1))
    found = grid_mtf_search.search(hours, days, closes)
    assert found.tried == 126
    assert [row.pair for row in _fixed(found)] == list(grid_mtf.PAIRS)
    row = dict(zip(grid_mtf.PAIRS, _fixed(found), strict=True))[("over_daily_9", "under_hourly_21")]
    assert len(row.trades) == 1
    bought, sold, paid, got = row.trades[0]
    assert (paid, got) == (Decimal("109.0"), Decimal("154.0"))
    assert sold is not None and bought < sold
    assert row.gain == pytest.approx((1 - LEG) ** 2 * 154 / 109 - 1)
    with pytest.raises(ValueError, match="80 days but 79"):
        grid_mtf_search.search(hours, days, closes[:-1])
    rising = _line(date(2024, 1, 1))
    cut = len(rising[0]) - 80
    open_ = grid_mtf_search.search(rising[0][:cut], rising[1][: cut // 4], rising[2][: cut // 4])
    pair = dict(zip(grid_mtf.PAIRS, _fixed(open_), strict=True))[
        ("over_daily_9", "under_hourly_21")
    ]
    assert pair.trades[-1][1] is None
    last = float(rising[0][cut - 1].close)
    assert pair.gain == pytest.approx((1 - LEG) ** 2 * last / float(pair.trades[-1][2]) - 1)
    by = dict(zip(grid_mtf.PAIRS, _fixed(found), strict=True))
    assert by[("over_daily_9", "under_hourly_21")].trades[0][0] == 36
    weak = by[("strength_under_30", "strength_over_75")]
    assert weak.trades[0][0] == 245
    paid, got = weak.trades[0][2:]
    assert got is not None and weak.gain == pytest.approx((1 - LEG) ** 2 * float(got / paid) - 1)
    late_hours, late_days, late_closes = _line(history_bars.SEALED_TO - timedelta(days=40))
    with pytest.raises(ValueError, match="sealed"):
        grid_mtf_search.search(late_hours, late_days, late_closes)


def test_every_hourly_pairing_is_tried_after_costs_and_reads_only_yesterdays_daily_close() -> None:
    """Today's daily close is never read: moving the last one changes no trade."""
    from lab import grid_mtf_search

    hours, days, closes = _line(date(2024, 1, 1))
    found = grid_mtf_search.search(hours, days, closes)
    moved = grid_mtf_search.search(hours, days, [*closes[:-1], 1.0])
    assert [(r.trades, r.gain) for r in moved.rows] == [(r.trades, r.gain) for r in found.rows]


def test_an_hourly_buy_fills_after_the_hour_that_decided_it_and_a_daily_one_at_its_first() -> None:
    """The hour's own close decides an hourly buy; a daily answer is yesterday's, known earlier."""
    import numpy as np

    buy = np.array([False, False, True, True, False, False])
    sell = np.zeros(6, dtype=np.bool_)
    assert _turns(buy, sell, 0) == [(2, None)]
    assert _turns(buy, sell, 1) == [(1, None)]


def test_a_sell_wins_its_hour_and_a_buy_that_stays_true_is_not_bought_again() -> None:
    """As `grid_mtf.held`: entry only on a turn to buy, and a sell in that hour loses the turn."""
    import numpy as np

    buy = np.array([True, True, True, True, True, True])
    sell = np.array([False, False, True, False, False, False])
    assert _turns(buy, sell, 0) == [(0, 2)]
    turn = np.array([False, True, True, False])
    assert _turns(turn, np.array([False, True, False, False]), 0) == []
