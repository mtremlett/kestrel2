"""Bollinger's pullback is held to the trades its published test lists before any verdict."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk import venues
from desk.store import Bar
from lab import reproduce
from lab.published import Case
from lab.published_epon import SECONDARY, TESTED
from lab.reproduce import Figure, Fill, Hand, Measure, Stated

RULE = "bollinger_pullback"
PAGE = "https://tradermarkus.com/setup-lab/bollinger-bands-gold/"
#: Markus, TraderMarkus, The Setup Lab, test 7: counted from his list of every trade, those bought
#: and sold from January 2010 to September 2016, and his worst fall as printed; each with how near
#: is the same, fixed on 1 January 2027 before the desk's code was run
COUNTED = (
    (Measure.TRADES, "31", "5"),
    (Measure.WINNERS, "64.5", "1.5"),  #: 20 of the 31
    (Measure.MEAN_GAIN, "0.49", "0.05"),
    (Measure.DRAWDOWN, "15.6", "3"),  #: June 2012 to April 2013, inside these years
)
OPENS = date(2009, 11, 24)  #: gold's first day after the archive's last hole before 2010
#: By hand: 90 is under the lower band of 95.1 and buys, filled at the next close, 95; 76 is held, a
#: fall of a fifth; 105 is over the average and sells, filled at 114, a gain of a fifth.
CLOSES = (*[100] * 20, 90, 95, 76, 105, 114)
BY_HAND = {
    Measure.TRADES: Decimal(1),
    Measure.WINNERS: Decimal(100),
    Measure.MEAN_GAIN: Decimal(20),
    Measure.DRAWDOWN: Decimal(20),
}


def _figure() -> Figure:
    kept = [figure for figure in reproduce.FIGURES if figure.strategy == RULE]
    assert len(kept) == 1, "the Bollinger pullback has no printed figure on file"
    return kept[0]


def _bars(closes: tuple[int, ...], days: tuple[date, ...]) -> list[Bar]:
    made = Case("", tuple(Decimal(close) for close in closes), ()).bars()
    return [replace(bar, day=day) for bar, day in zip(made, days, strict=True)]


def test_the_bollinger_pullback_waits_for_the_figure_counted_from_its_published_trades() -> None:
    """The figure is on file number by number with its page, market and years, labelled second
    hand, its record keeps the page's own totals, and no verdict comes before its reproduction.
    Gold's bars before the named first day, where the archive has holes, are not read; a hole
    after it is still refused."""
    figure = _figure()
    assert [(s.measure, s.value, s.within) for s in figure.stated] == [
        (measure, Decimal(value), Decimal(near)) for measure, value, near in COUNTED
    ]
    assert (figure.line.symbol, figure.line.venue) == ("GC=F", "US")
    assert (figure.start, figure.end) == (date(2010, 1, 1), date(2016, 9, 30))
    assert (figure.fill, figure.cash, figure.held) == (Fill.NEXT_CLOSE, None, False)
    assert figure.hand is Hand.SECOND, "another man's run of Bollinger's bands, labelled so"
    assert figure.opens == OPENS
    with pytest.raises(ValueError, match="read from a day after its years begin"):
        replace(figure, opens=figure.start + timedelta(1))
    record = TESTED[RULE]
    assert record.page == PAGE and PAGE in figure.source and record.candidate
    (printed,) = SECONDARY[RULE]
    assert printed.page == PAGE and printed.figures["TRADES"] == Decimal(106)
    for word in ("106", "83", "15.6", "2000", "2026", "next day's close"):
        assert word in record.said(), word
    with pytest.raises(ValueError, match="no verdict before its published result"):
        reproduce.settled(RULE, ())

    days = tuple(venues.sessions("US", OPENS, date(2010, 3, 31))[: len(CLOSES)])
    bars = _bars(CLOSES, days)
    #: 23 November 2009 is the archive's own hole; read, these wild closes would move the bands
    before = _bars((500, 900, 500), (date(2009, 11, 18), date(2009, 11, 19), date(2009, 11, 20)))
    stated = tuple(Stated(measure, value, Decimal(0)) for measure, value in BY_HAND.items())
    planted = replace(figure, start=days[0], end=days[-1], stated=stated)
    found = reproduce.reproduce(planted, [*before, *bars]).found
    assert {f.stated.measure: f.measured for f in found} == BY_HAND
    with pytest.raises(ValueError, match="session with no bar"):
        reproduce.reproduce(planted, [*before, *bars[:5], *bars[6:]])
