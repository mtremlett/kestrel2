"""weather - THE MARKET WEATHER RECORDED BEFORE IT ACTS (REG-01, REG-07): each line's realised
volatility, one reading a day, kept in a file beside the data and read by nothing that trades.

A day's reading is the standard deviation of the last VOL_DAYS daily returns up to that day's
close (the one `risk.volatility`), so it never reads a later bar (canon B3): cutting the bars
after T changes no reading up to T. Fewer than VOL_DAYS returns give no reading, never a guess.
Recording adds only days not yet written, so a second call changes nothing. Sizing by it waits
for its own pass of the ladder; this module only records.

Trend and breadth are read the same way from the desk's own bars: a line is above its trend on a
day when its close is over the mean of the last TREND_DAYS closes; the index's trend is its own
line's reading, and breadth is the share of lines above trend that day."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk.risk import volatility
from desk.store import Bar

#: Daily returns in one reading: about a trading month.
VOL_DAYS = 20
#: Closes in one trend mean: about ten weeks.
TREND_DAYS = 50


def _one_per_day(bars: Sequence[Bar]) -> list[date]:
    days = [bar.day for bar in bars]
    if len(set(days)) != len(days) or days != sorted(days):
        raise ValueError("bars must be one per day, oldest first, to be read in order")
    return days


def realised_volatility(bars: Sequence[Bar]) -> dict[date, Decimal]:
    """Each day's volatility from the VOL_DAYS returns ending on it; one bar a day."""
    days = _one_per_day(bars)
    closes = [float(bar.close) for bar in bars]
    moves = [closes[n] / closes[n - 1] - 1 for n in range(1, len(closes))]
    return {
        days[n + 1]: volatility(tuple(moves[n + 1 - VOL_DAYS : n + 1]))
        for n in range(VOL_DAYS - 1, len(moves))
    }


def above_trend(bars: Sequence[Bar]) -> dict[date, bool]:
    """Each day on which TREND_DAYS closes ending on it exist: is the close over their mean?"""
    _one_per_day(bars)
    return {
        bars[n].day: bars[n].close * TREND_DAYS
        > sum(b.close for b in bars[n + 1 - TREND_DAYS : n + 1])
        for n in range(TREND_DAYS - 1, len(bars))
    }


def breadth(lines: Mapping[str, Sequence[Bar]]) -> dict[date, Decimal]:
    """Each day's share of the lines with a trend reading that are above it."""
    votes: dict[date, list[bool]] = {}
    for bars in lines.values():
        for day, above in above_trend(bars).items():
            votes.setdefault(day, []).append(above)
    return {day: Decimal(sum(v)) / len(v) for day, v in sorted(votes.items())}


def _append_new(path: Path, key: str, readings: Mapping[date, object]) -> int:
    """Append the days of `readings` not yet in `path` (one json row a day); the count added."""
    held: set[str] = set()
    if path.exists():
        with path.open() as lines:
            held = {json.loads(line)["day"] for line in lines}
    fresh = [
        {"day": day.isoformat(), key: str(value)}
        for day, value in readings.items()
        if day.isoformat() not in held
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as out:
        out.writelines(json.dumps(row) + "\n" for row in fresh)
    return len(fresh)


def record(folder: Path, symbol: str, bars: Sequence[Bar]) -> int:
    """Append the volatility days of `symbol` not yet in `<symbol>.jsonl`; the count added."""
    return _append_new(folder / f"{symbol}.jsonl", "volatility", realised_volatility(bars))


def record_trend(folder: Path, lines: Mapping[str, Sequence[Bar]]) -> int:
    """Record each line's trend (`<symbol>.trend.jsonl`) and the breadth (`breadth.jsonl`)."""
    added = sum(
        _append_new(folder / f"{symbol}.trend.jsonl", "above", above_trend(bars))
        for symbol, bars in lines.items()
    )
    return added + _append_new(folder / "breadth.jsonl", "breadth", breadth(lines))
