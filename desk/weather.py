"""weather - THE MARKET WEATHER RECORDED BEFORE IT ACTS (REG-01, REG-07): each line's realised
volatility, one reading a day, kept in a file beside the data and read by nothing that trades.

A day's reading is the standard deviation of the last VOL_DAYS daily returns up to that day's
close (the one `risk.volatility`), never a later bar (canon B3); fewer returns give no reading.
The index's trend (its close above the mean of its last TREND_DAYS closes) and the breadth (the
share of lines so above, beside how many were read that day) are read alike, so a day read on 1
of 20 lines is never the market's. Recording adds only new days; acting waits on REG-07."""

from __future__ import annotations

import json
import os
import sys
from collections import deque
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from statistics import median
from typing import NamedTuple

from desk import bars, collector
from desk.lines import LINES
from desk.risk import volatility
from desk.store import Bar

#: The folder of a home that holds the weather, and the US line whose trend is the market's.
FOLDER, INDEX = "weather", "SPY"

#: The macro series each market day records, as the collector knew them at that day's close.
MACRO = ("T10Y2Y", "BAMLH0A0HYM2", "VIXCLS", "VXVCLS")

#: Daily returns in one reading: about a trading month.
VOL_DAYS = 20
#: Closes in the mean an index or line is judged above or below: about ten trading weeks.
TREND_DAYS = 50

#: The four kinds: closes in the long mean, earlier swings a day's swing is ranked among, closes
#: moves in the path looked back over, and the share of that path a market getting somewhere nets.
KIND_TREND_DAYS, KIND_RANK_DAYS, KIND_PATH_DAYS = 200, 252, 20
KIND_NET_SHARE = Decimal("0.3")


class Kind(StrEnum):
    """A market's weather at one moment, or not yet enough history to name it."""

    UP = "up"
    DOWN = "down"
    CHOPPY = "choppy"
    HIGH_SWING = "high swing"
    WARMING = "warming"


def kind_at(bars: Sequence[Bar], day: date, price: Decimal) -> Kind:
    """The weather at `price` on `day`, from the daily closes dated before `day` (canon B3):
    high swing when the last VOL_DAYS returns swing more than the median of the KIND_RANK_DAYS
    swings before; else choppy when the last KIND_PATH_DAYS moves net under KIND_NET_SHARE of
    their path; else up above the mean of KIND_TREND_DAYS closes, down at or below it."""
    closes = [bar.close for bar in bars if bar.day < day] + [price]
    if len(closes) <= VOL_DAYS + KIND_RANK_DAYS:
        return Kind.WARMING
    recent = [float(close) for close in closes[-(VOL_DAYS + KIND_RANK_DAYS + 1) :]]
    returns = [after / before - 1 for before, after in zip(recent, recent[1:], strict=False)]
    swings = [volatility(tuple(returns[n : n + VOL_DAYS])) for n in range(KIND_RANK_DAYS + 1)]
    if swings[-1] > median(swings[:-1]):
        return Kind.HIGH_SWING
    run = closes[-(KIND_PATH_DAYS + 1) :]
    path = sum(abs(after - before) for before, after in zip(run, run[1:], strict=False))
    if not path or abs(run[-1] - run[0]) < KIND_NET_SHARE * path:
        return Kind.CHOPPY
    return Kind.UP if price * KIND_TREND_DAYS > sum(closes[-KIND_TREND_DAYS:]) else Kind.DOWN


def realised_volatility(bars: Sequence[Bar]) -> dict[date, Decimal]:
    """Each day's volatility from the VOL_DAYS returns ending on it; one bar a day."""
    days = [bar.day for bar in bars]
    if len(set(days)) != len(days) or days != sorted(days):
        raise ValueError("bars must be one per day, oldest first, to be read in order")
    closes = [float(bar.close) for bar in bars]
    moves = [closes[n] / closes[n - 1] - 1 for n in range(1, len(closes))]
    return {
        days[n + 1]: volatility(tuple(moves[n + 1 - VOL_DAYS : n + 1]))
        for n in range(VOL_DAYS - 1, len(moves))
    }


def above_trend(bars: Sequence[Bar]) -> dict[date, bool]:
    """Each day whether its close is above the mean of the TREND_DAYS closes ending on it."""
    days = [bar.day for bar in bars]
    if len(set(days)) != len(days) or days != sorted(days):
        raise ValueError("bars must be one per day, oldest first, to be read in order")
    closes = [bar.close for bar in bars]
    return {
        days[n]: closes[n] > sum(closes[n + 1 - TREND_DAYS : n + 1]) / TREND_DAYS
        for n in range(TREND_DAYS - 1, len(closes))
    }


class Breadth(NamedTuple):
    """A day's breadth: the share (four places) above trend of the `read` lines with a reading."""

    share: Decimal
    read: int


def _breadth(above: Sequence[bool]) -> Breadth:
    return Breadth((Decimal(sum(above)) / len(above)).quantize(Decimal("0.0001")), len(above))


def breadth(lines: Mapping[str, Sequence[Bar]]) -> dict[date, Breadth]:
    """Each day the share of the lines with a reading that stand above their trend, and how many."""
    readings = [above_trend(bars) for bars in lines.values()]
    days = sorted({day for reading in readings for day in reading})
    return {day: _breadth([r[day] for r in readings if day in r]) for day in days}


def moves(lines: Mapping[str, Sequence[Bar]]) -> dict[date, tuple[int, int]]:
    """Each day how many of the lines closed up, and down, on their own previous close."""
    tally: dict[date, list[int]] = {}
    for days in lines.values():
        for before, after in zip(days, days[1:], strict=False):
            count = tally.setdefault(after.day, [0, 0])
            count[0] += after.close > before.close
            count[1] += after.close < before.close
    return {day: (count[0], count[1]) for day, count in tally.items()}


def _held(path: Path) -> set[str]:
    """The days a file already holds."""
    if not path.exists():
        return set()
    with path.open() as lines:
        return {json.loads(line)["day"] for line in lines}


def _append(path: Path, rows: Sequence[dict[str, str]]) -> int:
    """Append the rows whose day the file does not hold yet; the count added."""
    held = _held(path)
    fresh = [row for row in rows if row["day"] not in held]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as out:
        out.writelines(json.dumps(row) + "\n" for row in fresh)
    return len(fresh)


def record(folder: Path, symbol: str, bars: Sequence[Bar]) -> int:
    """Append the days of `symbol` not yet in its file `folder/<symbol>.jsonl`; the count added."""
    rows = [
        {"day": day.isoformat(), "volatility": str(vol)}
        for day, vol in realised_volatility(bars).items()
    ]
    return _append(folder / f"{symbol}.jsonl", rows)


def record_market(folder: Path, root: Path, index: str, lines: Mapping[str, Sequence[Bar]]) -> int:
    """Append each day's index trend and breadth, read on `read` of the `of` lines given, and the
    advances and declines (the lines closing up, and down, on their own previous close), and the
    MACRO series as the collector (in `root`) knew them at that day's close, to
    `folder/market.jsonl`; a day with no value is blank, never carried; the count added."""
    shares, moved = breadth(lines), moves(lines)
    path = folder / "market.jsonl"
    held = _held(path)
    rows = [
        {
            "day": day.isoformat(),
            "index": index,
            "above": str(above),
            "breadth": str(shares[day].share),
            "read": str(shares[day].read),
            "of": str(len(lines)),
            "advances": str(moved.get(day, (0, 0))[0]),
            "declines": str(moved.get(day, (0, 0))[1]),
            **_macro_at(root, day),
        }
        for day, above in above_trend(lines[index]).items()
        if day.isoformat() not in held
    ]
    return _append(path, rows)


def _macro_at(root: Path, day: date) -> dict[str, str]:
    """Each MACRO series' value dated `day` as known by its close, blank when none; beside it the
    newest value known by that close and the day it is of (`<series>_known`, `<series>_day`)."""
    close = datetime.combine(day, time.max, UTC)
    row: dict[str, str] = {}
    for series in MACRO:
        known = collector.macro(root, series, close)
        row[series] = str(dict(known).get(day, ""))
        newest = known[-1] if known else None
        row[f"{series}_known"] = str(newest[1]) if newest else ""
        row[f"{series}_day"] = newest[0].isoformat() if newest else ""
    return row


def blanks(folder: Path) -> str:
    """What the newest recorded day lacks, said: how many of the MACRO values are blank, and which;
    empty when no day is recorded yet."""
    path = folder / "market.jsonl"
    if not path.exists():
        return ""
    with path.open() as lines:
        newest = deque(lines, maxlen=1)  # streamed: the file grows a day at a time
    if not newest:
        return ""
    row = json.loads(newest[0])
    missing = [series for series in MACRO if row[series] == ""]
    named = f": {' '.join(missing)}" if missing else ""
    return f"{len(missing)} of {len(MACRO)} values of {row['day']} blank{named}"


def main(home: Path) -> int:
    """THE COMMAND: read each line's daily bars through the one door, record each line's volatility
    and the US reference line's trend and breadth over the lines held, under `home/weather`."""
    folder = home / FOLDER
    held: dict[str, tuple[Bar, ...]] = {}
    never: list[str] = []
    for line in LINES:
        try:
            held[line.symbol] = bars.daily(home / bars.LIVE, line)
        except LookupError:  # the store never held this line: it has no weather, and is named
            never.append(line.symbol)
    added = sum(record(folder, symbol, days) for symbol, days in held.items())
    market = record_market(folder, home, INDEX, held)
    sys.stdout.write(f"weather: {added} volatility days and {market} market days recorded\n")
    now = []
    for s, b in held.items():
        now.append(f"{s} {kind_at(b, b[-1].day, b[-1].close) if b else 'no close'}")
    sys.stdout.write(f"weather: at the latest close: {', '.join(now)}\n")
    sys.stdout.write(f"weather: never held, not read: {' '.join(never)}\n" * bool(never))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(os.environ["KESTREL2_DATA"])))
