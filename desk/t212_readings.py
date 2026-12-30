"""t212_readings - what is told and remembered of a Trading 212 holding's RSI(14) and CCI(20)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import FIVE, Five, Timed
from desk.store import Bar
from desk.strategy_parts import ZERO, _Wilder, rsi
from desk.t212_track import Holding, shown
from desk.t212_words import OLD_PRICE

Priced = Bar | Five | Timed  #: a bar of any span: its high, low and close are read
Reader = Callable[[Line, str], Sequence[Priced]]
UNREAD = (LookupError, OSError, sqlite3.Error)  #: a store that has no bars, or is locked
#: The spans he named, shortest first, each with the stored span it is read from.
TIMEFRAMES = (("5m", FIVE), ("15m", "15m"), ("1h", "1h"), ("4h", "4h"), ("1d", "daily"))
RSI_PERIOD, CCI_PERIOD = 14, 20
RSI_LOW, RSI_HIGH = Decimal(30), Decimal(70)  #: oversold under, overbought over (his 20 Dec)
CCI_LIMIT = Decimal(100)  #: CCI oversold under -100, overbought over +100
LAMBERT = Decimal("0.015")  #: Lambert's constant, so most CCI readings fall within 100
SPAN_STALE = timedelta(days=4)  #: a span whose newest bar is older is stale: a long weekend passes


def rsi_of(closes: Sequence[Decimal]) -> Decimal | None:
    """Wilder's RSI(14) at the last close; None short of fifteen closes or on an unmoved line."""
    gain, loss = _Wilder(RSI_PERIOD), _Wilder(RSI_PERIOD)
    up = down = None
    for prior, close in zip(closes, closes[1:], strict=False):
        up, down = gain.add(max(close - prior, ZERO)), loss.add(max(prior - close, ZERO))
    if up is None or down is None or up == down == ZERO:
        return None
    return rsi(up, down)


def cci_of(seen: Sequence[Priced]) -> Decimal | None:
    """Lambert's CCI(20) of typical prices at the last bar; None short of twenty or if flat."""
    typical = [(b.high + b.low + b.close) / 3 for b in seen[-CCI_PERIOD:]]
    if len(typical) < CCI_PERIOD:
        return None
    mean = sum(typical, ZERO) / CCI_PERIOD
    spread = sum((abs(t - mean) for t in typical), ZERO) / CCI_PERIOD
    return None if spread == 0 else (typical[-1] - mean) / (LAMBERT * spread)


def zones(seen: Sequence[Priced]) -> dict[str, tuple[str, Decimal]]:
    """Each indicator past its line on these bars: name -> (oversold | overbought, its value)."""
    out = {}
    index, cci = rsi_of([b.close for b in seen]), cci_of(seen)
    if index is not None and not RSI_LOW <= index <= RSI_HIGH:
        out["RSI"] = ("oversold" if index < RSI_LOW else "overbought", index)
    if cci is not None and not -CCI_LIMIT <= cci <= CCI_LIMIT:
        out["CCI"] = ("oversold" if cci < 0 else "overbought", cci)
    return out


def _old(line: Line, newest: date, at: datetime) -> bool:
    """Whether bars are over SPAN_STALE old and two sessions since; no calendar is old."""
    if at.date() - newest <= SPAN_STALE:
        return False
    try:
        since = venues.sessions(line.venue, newest + timedelta(1), at.date())
        ended = [d for d in since if venues.hours(line.venue, d).auction <= at]
    except ValueError:  # reason: no calendar for the venue or year: told as before
        return True
    return len(ended) >= 2


def crossings(h: Holding, price: Decimal, line: Line, read: Reader, at: datetime) -> dict[str, str]:
    """RSI and CCI past their lines on each span; one unread or stale is told, never calm."""
    out = {}
    for name, stored in TIMEFRAMES:
        try:
            seen, why = read(line, stored), ""
        except UNREAD as err:  # reason: one span unread is told, the rest go on
            seen, why = (), str(err)
        last = seen[-1] if seen else None
        when = last.day if isinstance(last, Bar) else last.start.date() if last else None
        if not why and len(seen) < max(RSI_PERIOD + 1, CCI_PERIOD):
            why = f"{len(seen)} bars, {max(RSI_PERIOD + 1, CCI_PERIOD)} needed"
        elif not why and when is not None and _old(line, when, at):
            why = f"the newest bar is of {when}"
        if why:
            out[f"{h.isin} {name} unread"] = f"T212 DATA: {h.ticker} {name} RSI/CCI not read: {why}"
            continue
        for ind, (zone, value) in zones(seen).items():
            out[f"{h.isin} {name} {ind} {zone}"] = (
                f"T212 {ind} {zone.upper()}: {h.ticker} {name} {ind} {value:.1f},"
                f" price {shown(price, h.unit)}"
            )
    return out


def at_look(
    held: Iterable[tuple[Holding, Decimal, Line | None, tuple[str, str]]],
    read: Reader,
    told: Mapping[str, str],
    at: datetime,
) -> tuple[dict[str, str], dict[str, str]]:
    """What to remember and what to send of each (holding, price, line, age of price), by key."""
    kept, send = dict[str, str](), dict[str, str]()
    for h, price, line, age in held:
        found = crossings(h, price, line, read, at) if line else {}
        if age[0] == OLD_PRICE:  #: no reading of an old price: those he was told stand as told
            found = {k: w for k, w in found.items() if k.endswith(" unread")}
            found |= {k: w for k, w in told.items() if k.startswith(h.isin) and k[-7:] != " unread"}
        kept |= found
        send |= {k: f"{w}\n{age[1]}" for k, w in found.items() if k not in told}
    return kept, send
