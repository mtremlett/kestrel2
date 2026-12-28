"""intraday - the opening range breakout on five-minute bars (Crabel, Day Trading with Short Term
Price Patterns and Opening Range Breakout, 1990), a research rule: it is in no desk mapping and
never trades until it passes the ladder. The range is the session's first six bars (30 minutes);
after them buy a close above its high, sell a close under its low, and be out at the last bar.

Beside it stand the other two short-term rules and `lines`, the lines the store holds a span's
bars for. The old ladder's set that priced and judged them never ran and went with that ladder."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar

from desk import venues
from desk.intraday import Span
from desk.lines import LINES, Line
from desk.rollup import Candle
from desk.strategy import _Window, lower_band
from lab import history_bars, universe

RANGE_MINUTES = 30  #: the opening range: the session's first thirty minutes, whatever the bar
BAND_BARS = 20  #: Bollinger's band: the session's last twenty closes, of whatever span


class OpeningRangeBreakout:
    """Crabel's opening range breakout on five-minute bars, a new session resetting the range."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.seen = 0
        self.high = self.low = Decimal(0)

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = venues.open_at(self.venue, bar.start)
        if found is None:
            raise ValueError(f"{bar.start}: outside {self.venue}'s session")
        if found.open != self.opened:
            self.opened, self.seen, self.high, self.low = found.open, 0, bar.high, bar.low
        if self.seen < RANGE_MINUTES // self.span.value:
            self.seen += 1
            self.high, self.low = max(self.high, bar.high), min(self.low, bar.low)
            return False
        if bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        return bar.close >= self.low if holding else bar.close > self.high


class IntradayMeanReversion:
    """Bollinger's bands (Bollinger on Bollinger Bands, 2001) on bars of the span, 20 bars and 2
    deviations counted within the session: buy a close under the lower band, sell a close over
    the middle, be out at the last bar. Each session refills the band, holding nothing till full."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.closes = _Window(BAND_BARS)

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = venues.open_at(self.venue, bar.start)
        if found is None:
            raise ValueError(f"{bar.start}: outside {self.venue}'s session")
        if found.open != self.opened:
            self.opened, self.closes = found.open, _Window(BAND_BARS)
        self.closes.add(bar.close)
        if not self.closes.full or bar.start + timedelta(minutes=self.span.value) >= found.close:
            return False
        mean = self.closes.mean()
        if holding:
            return bar.close <= mean
        return bar.close < lower_band(mean, self.closes.deviation())


BUY_AT, SELL_AT = time(11, 0), time(13, 30)  #: London clock times a bar's end is read against
MEND_STOP = Decimal("0.01")  #: the share under the buying close at which a close sells at once


class MorningMend:
    """A London-traded line on US shares bought at the close of the bar ending 11:00 London when
    that close is under the session's first open, sold at the close of the bar ending 13:30 or at
    the first close a hundredth or more under its buying close; nothing else (the 17 Dec find)."""

    span: ClassVar[Span] = Span.FIVE_MINUTES
    picked_from: ClassVar[int] = 34_335  #: the variants the 17 Dec search picked this from

    def __init__(self, venue: str = "LSE") -> None:
        self.venue = venue
        self.opened: datetime | None = None
        self.first = self.bought = Decimal(0)

    def step(self, bar: Candle, holding: bool) -> bool:
        """Shown the next bar after its close: whether to be in the market from here."""
        found = venues.open_at(self.venue, bar.start)
        if found is None:
            raise ValueError(f"{bar.start}: outside {self.venue}'s session")
        if found.open != self.opened:
            self.opened, self.first = found.open, bar.open
        end = venues.uk_time(bar.start + timedelta(minutes=self.span.value)).time()
        if holding:
            return end < SELL_AT and bar.close > self.bought * (1 - MEND_STOP)
        if end == BUY_AT and bar.close < self.first:
            self.bought = bar.close
            return True
        return False


HELD = "SELECT venue, symbol FROM held WHERE span = ?"
RULES: dict[str, type[OpeningRangeBreakout] | type[IntradayMeanReversion]] = {
    "opening_range_breakout": OpeningRangeBreakout,
    "intraday_mean_reversion": IntradayMeanReversion,
}
UNSET_RULES = {"morning_mend": MorningMend}  #: rules written, refused by name, in no set yet


def minutes(venue: str) -> int:
    """How long the venue's session runs, read from a reference day of its published hours."""
    day = venues.sessions(venue, date(2026, 1, 5), date(2026, 1, 9))[0]
    found = venues.hours(venue, day)
    return int((found.close - found.open).total_seconds() // 60)


def lines(home: Path, span: str) -> tuple[Line, ...]:
    """The lines the store holds bars of the span for, the desk's own first, then the research
    list's, as `history_bars.lines` reads the daily ones."""
    file = history_bars.database(home)
    if not file.is_file():
        raise FileNotFoundError(f"{file}: no live database to take the {span} set's lines from")
    with closing(sqlite3.connect(file)) as held:
        kept = set(held.execute(HELD, (span,)).fetchall())
    both = dict.fromkeys((*LINES, *universe.UNIVERSE))
    return tuple(line for line in both if (line.venue, line.symbol) in kept)
