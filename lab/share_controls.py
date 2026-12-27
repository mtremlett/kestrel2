"""The two controls a single-share answer is read against.

The chance control buys each share a strategy traded for the same number of sessions, on a day
drawn with a fixed seed from the days that share traded with room for the whole hold. The holding
control names, on each chosen day, the shares that rose most over the look-back to that day, read
from bars up to that day alone; a share not yet listed for the whole look-back, or gone by the
day, is left out. Neither changes a mark, a rung or an answer: each is a yardstick beside one.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from random import Random

from desk.store import Bar
from desk.store_parts import upto


@dataclass(frozen=True)
class Trade:
    name: str  #: the share bought
    day: date  #: the session it was bought on
    hold: int  #: the sessions it was held


def on_chance_days(
    trades: Sequence[Trade], traded: Mapping[str, Sequence[date]], seed: int
) -> tuple[Trade, ...]:
    """Each trade again, its share and hold kept, on a day drawn by `seed` from those it traded
    with `hold` sessions after it; a share with no such day is refused by name."""
    draw = Random(seed)  # noqa: S311 - a repeatable draw, not a secret
    out = []
    for t in trades:
        room = list(traded[t.name])[: len(traded[t.name]) - t.hold]
        if t.hold < 1 or not room:
            raise ValueError(f"{t.name}: no traded day leaves room to hold {t.hold} sessions")
        out.append(Trade(t.name, draw.choice(room), t.hold))
    return tuple(out)


def strongest_held(
    bars: Mapping[str, Sequence[Bar]], days: Sequence[date], back: int, top: int
) -> dict[date, tuple[str, ...]]:
    """On each day, the `top` shares by their gain over the `back` sessions to it, strongest
    first, only shares with a bar that day and `back` sessions before it counted."""
    if back < 1 or top < 1:
        raise ValueError(f"look-back {back} or count {top} is under one")
    held = {}
    for day in days:
        gains = []
        for name, line in bars.items():
            n = upto(line, day)
            if n > back and line[n - 1].day == day:
                gains.append((line[n - 1].close / line[n - 1 - back].close, name))
        held[day] = tuple(name for _, name in sorted(gains, key=lambda g: (-g[0], g[1]))[:top])
    return held
