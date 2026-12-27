"""The single-share design's two controls: each trade's share bought on a chance day for the
same hold, and on each trade's day the shares strongest by their gain to it; one command
prints both from a file of prices and a file of trades, and writes nothing."""

from __future__ import annotations

import argparse
import csv
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np

from desk.store import Bar


@dataclass(frozen=True)
class Trade:
    """One trade of a strategy: its share, the day it was bought and its sessions held."""

    share: str
    day: date
    hold: int


def chance_days(
    trades: Sequence[Trade], bars: Mapping[str, Sequence[Bar]], seed: int
) -> list[Trade]:
    """Each trade's share and hold on a day drawn by `seed` from the days that share traded
    with room for the whole hold after it; a share with no such day is refused by name."""
    pick = np.random.default_rng(seed)
    out = []
    for trade in trades:
        days = [bar.day for bar in bars.get(trade.share, ())]
        room = days[: max(len(days) - trade.hold, 0)]
        if not room:
            raise ValueError(f"{trade.share}: no day with room for a hold of {trade.hold}")
        out.append(Trade(trade.share, room[int(pick.integers(len(room)))], trade.hold))
    return out


def strongest_held(
    bars: Mapping[str, Sequence[Bar]], day: date, back: int, count: int
) -> tuple[str, ...]:
    """The `count` shares of greatest gain over the `back` sessions to `day`, read from bars
    up to that day alone; a share without a bar that day or a full look-back is left out."""
    gains: list[tuple[Decimal, str]] = []
    for name, line in bars.items():
        seen = [bar for bar in line if bar.day <= day]
        if len(seen) <= back or seen[-1].day != day:
            continue
        gains.append((seen[-1].close / seen[-1 - back].close, name))
    return tuple(name for _, name in sorted(gains, key=lambda g: (-g[0], g[1]))[:count])


def _prices(path: Path) -> dict[str, list[Bar]]:
    """The prices file, one row per share and day with its close, as bars in day order."""
    out: dict[str, list[Bar]] = {}
    with path.open(encoding="utf-8", newline="") as rows:
        for row in csv.DictReader(rows):
            c = Decimal(row["close"])
            bar = Bar(date.fromisoformat(row["day"]), c, c, c, c, 0)
            out.setdefault(row["share"], []).append(bar)
    return {name: sorted(line, key=lambda b: b.day) for name, line in out.items()}


def _trades(path: Path) -> list[Trade]:
    """The trades file, one row per trade: its share, day and hold."""
    with path.open(encoding="utf-8", newline="") as rows:
        return [
            Trade(r["share"], date.fromisoformat(r["day"]), int(r["hold"]))
            for r in csv.DictReader(rows)
        ]


def main(argv: Sequence[str]) -> int:
    """Print each trade's chance day and each trade day's strongest shares; write nothing."""
    ask = argparse.ArgumentParser(prog="python -m lab.share_controls")
    ask.add_argument("prices", type=Path)
    ask.add_argument("trades", type=Path)
    ask.add_argument("--seed", type=int, required=True)
    ask.add_argument("--back", type=int, required=True)
    ask.add_argument("--count", type=int, required=True)
    got = ask.parse_args(argv)
    bars, trades = _prices(got.prices), _trades(got.trades)
    for t in chance_days(trades, bars, got.seed):
        sys.stdout.write(f"chance {t.share} {t.day.isoformat()} {t.hold}\n")
    for day in sorted({t.day for t in trades}):
        names = " ".join(strongest_held(bars, day, got.back, got.count))
        sys.stdout.write(f"strongest {day.isoformat()} {names}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
