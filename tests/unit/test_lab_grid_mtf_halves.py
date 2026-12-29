"""Each hourly pair's kept result tells its earlier and later years apart (RB-830)."""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars as store
from desk import venues
from desk.bars import Source
from desk.spans import Timed
from desk.store import Bar
from lab import grid_mtf, grid_mtf_search, history_bars, universe
from lab.grid_search import LEG, Trade

VUSA = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("VUSA", "LSE"))


def test_each_kept_pair_tells_its_earlier_and_later_years_apart(tmp_path: Path) -> None:
    end = history_bars.SEALED_TO
    days = venues.sessions("LSE", end - timedelta(300), end)
    closes = [Decimal(100)]  # twenty days up by one, ten down by two, over and over
    while len(closes) < len(days):
        closes.append(closes[-1] + (1 if len(closes) % 30 < 20 else -2))
    hourly = days[40:]  # the hours start later than the daily bars, as a vendor's do
    hours = [
        Timed("1h", datetime.combine(d, time(h), UTC), c, c, c, c, 10)
        for d, c in zip(hourly, closes[40:], strict=True)
        for h in (10, 11, 12, 13)
    ]
    with store.writing(history_bars.database(tmp_path), Source.ARCHIVE) as opened:
        opened.days(VUSA, [Bar(d, c, c, c, c, 1000) for d, c in zip(days, closes, strict=True)])
        opened.timed(VUSA, "1h", hours)

    assert grid_mtf_search.main(["VUSA"], {"KESTREL2_DATA": str(tmp_path)}) == 0

    half = len(hourly) // 2
    want = grid_mtf_search.search(hours, days, [float(c) for c in closes])
    file = tmp_path / "grid_search" / "hourly-pairs-LSE-VUSA.jsonl"
    rows = [json.loads(ln) for ln in file.read_text(encoding="utf-8").splitlines()]
    seen = [0, 0]
    for row, made in zip(rows, want.rows, strict=True):
        grown = [1.0, 1.0]
        for bought, sold, paid, got in made.trades:
            later = int(bought >= 4 * half)
            seen[later] += 1
            out = hours[-1].close if sold is None or got is None else got
            if not later and (sold is None or sold >= 4 * half):
                mark = hours[4 * half - 1].close
                grown[0] *= (1 - LEG) * float(mark / paid)
                grown[1] *= (1 - LEG) * float(out / mark)
            else:
                grown[later] *= (1 - LEG) ** 2 * float(out / paid)
        assert row["cut"] == str(hourly[half])
        assert row["earlier"] == pytest.approx(grown[0] - 1)
        assert row["later"] == pytest.approx(grown[1] - 1)
        assert math.isclose((1 + row["earlier"]) * (1 + row["later"]), 1 + row["gain"])
    assert all(seen), "the planted line no longer trades in both halves"


def test_a_trade_held_across_the_cut_gives_the_earlier_half_nothing_later() -> None:
    """The line doubles only after the cut: the earlier half, which picks the winner, sees none."""
    days = (date(2024, 1, 1), date(2024, 1, 2))
    hours = [
        Timed("1h", datetime.combine(d, time(h), UTC), c, c, c, c, 10)
        for d, c in zip(days, (Decimal(100), Decimal(200)), strict=True)
        for h in (10, 11)
    ]
    held: tuple[Trade, ...] = ((1, 3, Decimal(100), Decimal(220)), (1, None, Decimal(100), None))
    for trade, out in zip(held, (2.2, 2.0), strict=True):
        row = grid_mtf_search._row(grid_mtf.PAIRS[0], "fixed", (trade,), hours, days[1])
        assert (row.earlier, row.later) == pytest.approx((-LEG, (1 - LEG) * out - 1))
