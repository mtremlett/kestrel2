"""The weekly line of blocked signals, limit by limit (RB-252, NORTH_STAR M5)."""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import day_told, halt
from desk.lines import Line
from desk.store import Bar

BEFORE, SINCE = date(2025, 1, 31), date(2025, 2, 7)


def _went(symbol: str, close: int) -> tuple[Line, tuple[Bar, ...]]:
    """A line that closed at 100 before the week and at `close` at its end."""
    closes = (BEFORE, Decimal(100)), (SINCE, Decimal(close))
    bars = [Bar(d, c, c, c, c, 10**7) for d, c in closes]
    return Line(symbol, "LSE", "GBP", 1), tuple(bars)


def test_each_limits_stopped_signals_are_told_apart_with_what_they_saved_or_cost(
    tmp_path: Path,
) -> None:
    archive = dict([_went("AAA", 110), _went("BBB", 110), _went("CCC", 80)])
    for on, symbol, why in (
        (date(2025, 2, 3), "AAA", "5 holdings already, at most 5"),
        (date(2025, 2, 4), "BBB", "6 holdings already, at most 5"),
        (date(2025, 2, 4), "CCC", "one share costs more than the room of 900 pounds"),
    ):
        name = f"{on:%Y%m%d}-rsi2-{symbol}"
        halt.note(tmp_path, on, [halt.Blocked(name, halt.Blocker.GATE, 0, f"{name}: {why}")])
    told: list[str] = []
    day_told._blocked_week(tmp_path, archive, date(2025, 2, 10), lambda _n, w: told.append(w))
    (words,) = told
    assert "GATE 3" in words, "the gate's whole count is gone"
    limits = "holdings already, at most", "one share costs more than the room of"
    parts = re.split("|".join(limits), words)
    assert len(parts) == 3, f"each limit is not told once, by itself: {words}"
    first, other = parts[1:] if words.index(limits[0]) < words.index(limits[1]) else parts[:0:-1]
    assert "2" in first and "+10.0%" in first and "cost" in first, words
    assert "-20.0%" in other and "saved" in other, words
