"""Donchian's four-week rule is held to the trades its published test lists before any verdict."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from desk import venues
from lab import reproduce
from lab.published import Case
from lab.published_epon import SECONDARY, TESTED
from lab.reproduce import Fill, Hand, Measure, Stated

RULE = "donchian_channel_breakout"
PAGE = "https://tradermarkus.com/setup-lab/donchian-channel-gold/"
#: Markus, TraderMarkus, The Setup Lab, test 15: counted from his list of every trade, January
#: 2010 to September 2016, each with how near is the same, fixed before the desk's code was run
COUNTED = (
    (Measure.TRADES, "27", "5"),
    (Measure.WINNERS, "40.7", "1.5"),  #: 11 of the 27
    (Measure.MEAN_GAIN, "0.37", "0.05"),
)
OPENS = date(2009, 11, 24)  #: gold's first day after the archive's last hole before 2010
#: By hand, on closes alone: 101 is over the twenty closes of 100 and buys, filled at the next
#: close, 100; 99 is under the lowest close and sells, filled at 110, a gain of a tenth.
CLOSES = (*[100] * 20, 101, 100, 99, 110)
BY_HAND = {
    Measure.TRADES: Decimal(1),
    Measure.WINNERS: Decimal(100),
    Measure.MEAN_GAIN: Decimal(10),
}


def test_the_four_week_rule_waits_for_the_figure_counted_from_its_published_trades() -> None:
    """The figure is on file with its page, market and years, labelled second hand, its record
    keeps the page's own totals, and no verdict comes before its reproduction. The page drew its
    channel on closes, so wild highs and lows change nothing, and a figure that does not say so
    still reads them."""
    kept = [figure for figure in reproduce.FIGURES if figure.strategy == RULE]
    assert len(kept) == 1, "Donchian's four-week rule has no printed figure on file"
    figure = kept[0]
    assert [(s.measure, s.value, s.within) for s in figure.stated] == [
        (measure, Decimal(value), Decimal(near)) for measure, value, near in COUNTED
    ]
    assert (figure.line.symbol, figure.line.venue) == ("GC=F", "US")
    assert (figure.start, figure.end) == (date(2010, 1, 1), date(2016, 9, 30))
    assert (figure.fill, figure.cash, figure.held) == (Fill.NEXT_CLOSE, None, False)
    assert figure.hand is Hand.SECOND, "another man's run of Donchian's rule, labelled so"
    assert figure.opens == OPENS and figure.closes
    assert [one.strategy for one in reproduce.FIGURES if one.closes] == [RULE]
    with pytest.raises(ValueError, match="closes alone"):
        replace(figure, fill=Fill.NEXT_OPEN)
    record = TESTED[RULE]
    assert record.page == PAGE and PAGE in figure.source and record.candidate
    (printed,) = SECONDARY[RULE]
    assert printed.page == PAGE and printed.figures["TRADES"] == Decimal(105)
    for word in ("105", "50", "31.0", "2000", "2026", "next day's close", "closes alone"):
        assert word in record.said(), word
    with pytest.raises(ValueError, match="no verdict before its published result"):
        reproduce.settled(RULE, ())

    days = tuple(venues.sessions("US", OPENS, date(2010, 3, 31))[: len(CLOSES)])
    made = Case("", tuple(Decimal(close) for close in CLOSES), ()).bars()
    bars = [
        replace(bar, day=day, high=bar.close + 30, low=bar.close - 30)
        for bar, day in zip(made, days, strict=True)
    ]
    stated = tuple(Stated(measure, value, Decimal(0)) for measure, value in BY_HAND.items())
    planted = replace(figure, start=days[0], end=days[-1], stated=stated)
    found = reproduce.reproduce(planted, bars).found
    assert {f.stated.measure: f.measured for f in found} == BY_HAND
    with pytest.raises(ValueError, match="made no trade"):
        reproduce.reproduce(replace(planted, closes=False), bars)
