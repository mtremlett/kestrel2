"""Supertrend's published figure is filled where its page says: at the close after the signal."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from desk import venues
from lab import reproduce
from lab.published import Case
from lab.published_epon import SECONDARY, TESTED
from lab.reproduce import Measure, Stated

RULE = "supertrend_10_3"
#: By hand, each bar's range a point: 120 clears the upper band and buys, 90 is under the lower and
#: sells; 150 buys again and 100 sells. Filled at the NEXT close: 125 to 100 is -20%, 160 to 200 is
#: +25%, 2.5% on average, and the pound falls by half (0.8 x 100/160). Filled at the signal's own
#: close both trades lose; each bar opens a quarter over its close, so an open is told apart too.
CLOSES = (*[100] * 20, 120, 125, 90, *[100] * 20, 150, 160, 100, 200)
BY_HAND = {
    Measure.TRADES: Decimal(2),
    Measure.WINNERS: Decimal(50),
    Measure.MEAN_GAIN: Decimal("2.5"),
    Measure.DRAWDOWN: Decimal(50),
}


def _filled(closes: tuple[int, ...]) -> dict[Measure, Decimal]:
    """What the figure on file counts on planted bars of its own market, filled as it says."""
    (figure,) = (figure for figure in reproduce.FIGURES if figure.strategy == RULE)
    days = venues.sessions("US", date(2020, 1, 2), date(2020, 12, 31))[: len(closes)]
    made = Case("", tuple(Decimal(close) for close in closes), ()).bars()
    bars = tuple(
        replace(bar, day=day, open=bar.close + Decimal("0.25"))
        for bar, day in zip(made, days, strict=True)
    )
    stated = tuple(Stated(measure, value, Decimal(0)) for measure, value in BY_HAND.items())
    planted = replace(figure, start=days[0], end=days[-1], stated=stated)
    return {f.stated.measure: f.measured for f in reproduce.reproduce(planted, bars).found}


def test_supertrend_is_filled_at_the_close_after_its_signal_as_its_page_says() -> None:
    """The page: "Signals are read on the daily close; each trade happens at the next day's close."
    The figure on file is counted so, and both its records say so."""
    assert _filled(CLOSES) == BY_HAND, "not filled at the close after the signal"
    #: the last bar taken away, the second sale has no later close to fill at: one trade is left
    short = _filled(CLOSES[:-1])
    assert (short[Measure.TRADES], short[Measure.MEAN_GAIN]) == (Decimal(1), Decimal(-20))
    (printed,) = SECONDARY[RULE]
    for said in (TESTED[RULE].said(), printed.period):
        assert "next day's close" in said and "names no fill" not in said, said
