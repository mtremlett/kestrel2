"""The grind's daily line keeps the word find for a find (RB-829)."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from desk import venues
from desk.store import Bar
from lab import grind, history_bars, universe


def test_the_daily_line_never_calls_a_bare_gain_a_find(tmp_path: Path) -> None:
    line = {each.symbol: each for each in universe.UNIVERSE}["VUSA"]
    end = history_bars.SEALED_TO
    days = venues.sessions(line.venue, end - timedelta(200), end)
    bars = []
    for i, day in enumerate(days):
        close = Decimal(100 + i + (15 if i % 40 < 20 else 0))  # rising in steps, so (2, 5) gains
        bars.append(Bar(day, close, close, close, close, 1000))

    said = grind.run("ema_cross", [(2, 5)], [line], lambda _: bars, tmp_path, 1)

    assert "1 lines with a setting earning above nothing after costs" in said, said
    assert "finds earning" not in said, said
