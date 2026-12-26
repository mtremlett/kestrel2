"""A single share's quiet spell before a buy: depth, narrowing and dry volume, from that day and earlier."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

VOLUME_SPAN = 50  # sessions the recent volume is set against


@dataclass(frozen=True)
class Spell:
    """How a share rests on a day: fall below its high, range shrink and volume dried up."""

    depth: float  # 1 - close / highest high of the look-back
    shrink: float  # mean daily range of the recent span / that of the look-back
    dry: float  # mean volume of the recent span / that of the last VOLUME_SPAN sessions


def spell(
    high: Sequence[float],
    low: Sequence[float],
    close: Sequence[float],
    volume: Sequence[float],
    *,
    day: int,
    back: int,
    recent: int,
) -> Spell:
    """The spell on `day` from that day's bars and earlier; too few sessions is refused."""
    if not 1 <= recent <= min(back, VOLUME_SPAN):
        raise ValueError(
            f"recent span {recent} must be from one to {min(back, VOLUME_SPAN)} sessions"
        )
    need = max(back, VOLUME_SPAN)
    have = day + 1
    if have < need:
        raise ValueError(f"share has {have} sessions to day {day}; it needs {need}")
    span = range(have - back, have)
    ranges = [high[i] - low[i] for i in span]
    vols = [volume[i] for i in range(have - VOLUME_SPAN, have)]
    return Spell(
        depth=1 - close[day] / max(high[i] for i in span),
        shrink=fmean(ranges[-recent:]) / fmean(ranges),
        dry=fmean(vols[-recent:]) / fmean(vols),
    )
