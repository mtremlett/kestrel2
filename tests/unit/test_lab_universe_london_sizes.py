"""The night says by how much a London copy not kept differed from the broker's (RB-1215)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars
from desk.lines import TAG, Line
from desk.store import Bar
from lab import universe_london

TWIN = Line("ISF" + TAG, "LSE", "GBP", 1, adjusted=True)
DAYS = (date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5))


def _bars(*closes: str) -> tuple[Bar, ...]:
    prices = [Decimal(close) for close in closes]
    return tuple(Bar(day, p, p, p, p, 1) for day, p in zip(DAYS, prices, strict=True))


def test_a_copy_not_kept_says_how_far_each_day_moved_from_the_brokers_price(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker = _bars("100", "100", "100")
    monkeypatch.setattr(bars, "daily", lambda *_: broker)
    bad: set[tuple[str, str]] = set()
    # half a part in a hundred down on the second day, then fifteen up on the third
    said = universe_london.kept(tmp_path, {TWIN: _bars("100", "99.5", "114.425")}, bad)
    assert "2026-11-04 (-0.50 in 100)" in said, said
    assert "2026-11-05 (+15.00 in 100)" in said, said
    assert bad == {("ISF", "LSE")}
