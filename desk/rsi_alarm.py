"""rsi_alarm - the operator's alarm of 14 December: a zoo line's fourteen-bar RSI, worked from its
finished fifteen-minute bars only, is overbought above 70 and oversold below 40 (70 and 40 exactly
are neither). A line gives one alarm as its finished bar enters either zone, none again until it
has come back between them. An unfinished bar is left out; a line short of bars, or whose last
finished bar is stale, gives no alarm and is named. Nothing here sends an order."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum

from desk.rollup import Candle
from desk.strategy_parts import ZERO, _Wilder, rsi

PERIOD = 14
OVERBOUGHT = Decimal(70)
OVERSOLD = Decimal(40)
FIFTEEN = timedelta(minutes=15)
UNREAD_AFTER = (
    2 * FIFTEEN
)  #: the last finished bar ended longer ago than this: the line is not read


class Zone(Enum):
    """Where an RSI stands against the two lines."""

    OVERBOUGHT = "overbought"
    OVERSOLD = "oversold"


@dataclass(frozen=True)
class Alarm:
    """A line entering a zone on the finished bar that began at `at`."""

    symbol: str
    at: datetime
    zone: Zone
    index: Decimal


@dataclass(frozen=True)
class Reading:
    """What a line's finished bars say: its alarms after `after`, or why it was not read."""

    symbol: str
    alarms: tuple[Alarm, ...]
    unread: str | None


def _zone(index: Decimal) -> Zone | None:
    return Zone.OVERBOUGHT if index > OVERBOUGHT else Zone.OVERSOLD if index < OVERSOLD else None


def read(
    symbol: str, bars: Sequence[Candle], now: datetime, after: datetime | None = None
) -> Reading:
    """The line's alarms on finished bars that began after `after` (the last bar alarmed, kept by
    the caller), so a bar seen at every step alarms once; or the reason it cannot be read."""
    done = [bar for bar in bars if bar.start + FIFTEEN <= now]
    if len(done) <= PERIOD:
        return Reading(
            symbol, (), f"{symbol}: {len(done)} finished 15-minute bars, {PERIOD + 1} needed"
        )
    if now - (done[-1].start + FIFTEEN) > UNREAD_AFTER:
        return Reading(
            symbol, (), f"{symbol}: last finished 15-minute bar began {done[-1].start}, stale"
        )
    gain, loss = _Wilder(PERIOD), _Wilder(PERIOD)
    inside: Zone | None = None
    alarms: list[Alarm] = []
    for prior, bar in zip(done, done[1:], strict=False):
        up = gain.add(max(bar.close - prior.close, ZERO))
        down = loss.add(max(prior.close - bar.close, ZERO))
        if up is None or down is None:
            continue
        index = rsi(up, down)
        zone = _zone(index)
        if zone is not None and zone is not inside and (after is None or bar.start > after):
            alarms.append(Alarm(symbol, bar.start, zone, index))
        inside = zone
    return Reading(symbol, tuple(alarms), None)
