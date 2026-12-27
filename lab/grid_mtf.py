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


Bools = NDArray[np.bool_]
Pair = tuple[str, str]  #: a buy's name and a sell's name
_BUYS = (
    "over_daily_9", "over_daily_21", "over_daily_50", "daily_9_over_21", "daily_stacked",
    "strength_under_30", "strength_under_25",
)  # fmt: skip
_SELLS = (
    "under_hourly_21", "under_hourly_50", "under_either_hourly", "under_either_or_strength_75",
    "strength_over_75", "strength_over_80",
)  # fmt: skip
PAIRS: tuple[Pair, ...] = tuple((buy, sell) for buy in _BUYS for sell in _SELLS)
_STRENGTH = 14


def _average(line: NDArray[np.float64], length: int) -> NDArray[np.float64]:
    """Mean of the last `length` figures at each place; NaN until there are that many."""
    out = np.full(len(line), np.nan)
    if len(line) >= length:
        total = np.cumsum(np.insert(line, 0, 0.0))
        out[length - 1 :] = (total[length:] - total[:-length]) / length
    return out


def _strength(close: NDArray[np.float64], level: int) -> tuple[Bools, Bools]:
    """Whether Wilder's 14-bar strength is under, and over, `level`; false until it exists."""
    change = np.diff(close, prepend=close[:1])
    gain, loss = np.zeros(len(close)), np.zeros(len(close))
    for side, mean in ((np.maximum(change, 0.0), gain), (np.maximum(-change, 0.0), loss)):
        if len(close) > _STRENGTH:
            mean[_STRENGTH] = side[1 : _STRENGTH + 1].mean()
            for at in range(_STRENGTH + 1, len(close)):
                mean[at] = (mean[at - 1] * (_STRENGTH - 1) + side[at]) / _STRENGTH
    live = np.arange(len(close)) >= _STRENGTH
    return (
        live & (gain * (100 - level) < loss * level),
        live & (gain * (100 - level) > loss * level),
    )


def signals(
    hours: Sequence[Timed], days: Sequence[date], daily_close: Sequence[float]
) -> dict[Pair, tuple[Bools, Bools]]:
    """Every pair's (buy, sell) answer per hour; the daily parts read only the day before."""
    shut = np.array([float(bar.close) for bar in hours])
    daily = np.array(daily_close, dtype=np.float64)
    nine, twenty_one, fifty = (_average(daily, n) for n in (9, 21, 50))

    def seen(rule: NDArray[np.bool_]) -> Bools:
        return yesterdays(hours, days, [float(v) for v in rule]) > 0.5

    with np.errstate(invalid="ignore"):
        buys: dict[str, Bools] = {
            "over_daily_9": seen(daily > nine),
            "over_daily_21": seen(daily > twenty_one),
            "over_daily_50": seen(daily > fifty),
            "daily_9_over_21": seen(nine > twenty_one),
            "daily_stacked": seen((nine > twenty_one) & (twenty_one > fifty)),
            "strength_under_30": _strength(shut, 30)[0],
            "strength_under_25": _strength(shut, 25)[0],
        }
        low_21, low_50 = shut < _average(shut, 21), shut < _average(shut, 50)
        sells: dict[str, Bools] = {
            "under_hourly_21": low_21,
            "under_hourly_50": low_50,
            "under_either_hourly": low_21 | low_50,
            "under_either_or_strength_75": low_21 | low_50 | _strength(shut, 75)[1],
            "strength_over_75": _strength(shut, 75)[1],
            "strength_over_80": _strength(shut, 80)[1],
        }
    return {(b, s): (buys[b], sells[s]) for b, s in PAIRS}
