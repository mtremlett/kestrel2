"""rsi_alarm - the operator's alarm of 14 December: a zoo line's fourteen-bar RSI, worked from its
finished fifteen-minute bars only, is overbought above 70 and oversold below 40 (70 and 40 exactly
are neither). A line gives one alarm as its finished bar enters either zone, none again until it
has come back between them. An unfinished bar is left out; a line short of bars, or whose last
finished bar is stale, gives no alarm and is named. Nothing here sends an order."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum
from pathlib import Path

from desk import intraday, messenger, venues
from desk.messenger import Delivery
from desk.rollup import Candle
from desk.strategy_parts import ZERO, _Wilder, rsi

PERIOD = 14
OVERBOUGHT = Decimal(70)
OVERSOLD = Decimal(40)
FIFTEEN = timedelta(minutes=15)
STEP_MINUTES = 5  #: the desk's step; a bar finishes within this many minutes before a read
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
        if up == down == ZERO:  # a line that has not moved has no RSI, not an overbought one
            inside = None
            continue
        index = rsi(up, down)
        zone = _zone(index)
        if zone is not None and zone is not inside and (after is None or bar.start > after):
            alarms.append(Alarm(symbol, bar.start, zone, index))
        inside = zone
    return Reading(symbol, tuple(alarms), None)


RSI_NAME = (
    "rsi "  #: the name a message of alarms is kept under, then each alarm's key: symbol@bar's start
)


def _key(alarm: Alarm) -> str:
    return f"{alarm.symbol}@{alarm.at:%Y%m%d%H%M}"


def _owed(root: Path, now: datetime) -> list[messenger.Asked]:
    """Refused alarm messages worth sending again: a bar not yet stale, and a key not already
    delivered inside another message. Freshness is the bar's own time, never the last try's."""
    told = {
        k for d in messenger.deliveries(root) if d.name.startswith(RSI_NAME) for k in d.name.split()
    }
    owed = []
    for asked in messenger.waiting(root):
        keys = asked.name.split()[1:] if asked.name.startswith(RSI_NAME) else []
        bars = [datetime.strptime(k[-12:], "%Y%m%d%H%M").replace(tzinfo=now.tzinfo) for k in keys]
        if any(k not in told for k in keys) and now - (max(bars) + FIFTEEN) <= UNREAD_AFTER:
            owed.append(asked)
    return owed


def tell(root: Path, hot: Path, now: datetime, post: messenger.Post) -> Delivery | None:
    """The new alarms of every zoo line whose market is open, in one short message: each with
    its ticker, overbought or oversold, the RSI and its bar's time in London. An alarm already
    on the delivery record is not told again, across a restart too; none new sends nothing. A
    door that refuses raises its error, and the same words,
    left on the record, go again at the next
    step, one between bars too."""
    if now.minute % 15 >= STEP_MINUTES:  # no fifteen-minute bar finished since the step before
        owed = _owed(root, now)
        if not owed:
            return None
        keys = dict.fromkeys(k for a in owed for k in a.name.split()[1:])
        name = RSI_NAME + " ".join(keys)
        return messenger.send(root, now, name, _join(a.text for a in owed), post)
    told = {
        k for d in messenger.deliveries(root) if d.name.startswith(RSI_NAME) for k in d.name.split()
    }
    fresh: list[Alarm] = []
    for line in intraday.zoo_lines():
        if venues.open_at(line.venue, now) is None:
            continue
        try:
            bars = intraday.session(hot, line, intraday.Span.FIFTEEN_MINUTES, now.date())
        except LookupError:  # the store never held this line's bars: nothing to read
            continue
        fresh += [
            a
            for a in read(line.symbol, bars, now).alarms
            if _key(a) not in told and now - (a.at + FIFTEEN) <= UNREAD_AFTER
        ]
    if not fresh:
        return None
    rows = (
        f"RSI {a.zone.value} (London): {a.symbol} {a.zone.value} {a.index:.1f}"
        f" at {venues.uk_time(a.at):%H:%M}"
        for a in sorted(fresh, key=lambda a: a.zone is not Zone.OVERBOUGHT)
    )
    return messenger.send(root, now, RSI_NAME + " ".join(map(_key, fresh)), _join(rows), post)


def _join(texts: Iterable[str]) -> str:
    """Rows of the form 'head: item, item' joined into one row a head, heads in first-seen order,
    so any number of alarms, fresh or refused before, is one line a zone; none is lost."""
    heads: dict[str, list[str]] = {}
    for row in (r for text in texts for r in text.splitlines()):
        head, _, items = row.partition(": ")
        heads.setdefault(head, []).extend(i for i in items.split(", ") if i)
    return "\n".join(f"{h}: {', '.join(i)}" if i else h for h, i in heads.items())
