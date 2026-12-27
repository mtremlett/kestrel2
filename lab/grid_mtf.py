"""His hourly pairing: a daily buy rule read from yesterday, an hourly sell rule (RB-830)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import numpy as np
from numpy.typing import NDArray

from desk.spans import Timed
from lab.grid_daily_rule import yesterdays


def held(
    hours: Sequence[Timed],
    days: Sequence[date],
    daily_buy: Sequence[bool],
    hourly_sell: NDArray[np.bool_],
) -> NDArray[np.bool_]:
    """In the market per hour: bought at the first hour after a daily turn to buy, out on a sell.

    A day's own daily answer is never read by its hours: they see the day before's turn only.
    """
    if len(hourly_sell) != len(hours):
        raise ValueError(f"{len(hours)} hours but {len(hourly_sell)} hourly sell answers")
    turns = [
        now and not before for before, now in zip([False, *daily_buy], daily_buy, strict=False)
    ]
    seen = yesterdays(hours, days, [float(turn) for turn in turns]) > 0.5
    out = np.zeros(len(hours), dtype=np.bool_)
    inside = False
    last_day: date | None = None
    for at, bar in enumerate(hours):
        today = bar.start.date()
        first = today != last_day
        last_day = today
        if hourly_sell[at]:
            inside = False
        elif first and seen[at]:
            inside = True
        out[at] = inside
    return out
