"""Supertrend is held to the trades its published test lists before any verdict."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from lab import reproduce
from lab.published_epon import SECONDARY, TESTED
from lab.reproduce import Fill, Hand, Measure

RULE = "supertrend_10_3"
PAGE = "https://tradermarkus.com/setup-lab/supertrend-indicator-sp500/"
#: Markus, TraderMarkus, The Setup Lab, test 17: counted from his list of every trade, those bought
#: and sold from 1994 to 2024, and his worst fall as printed; each with how near is the same,
#: fixed on 1 January 2027 before the desk's code was run
COUNTED = (
    (Measure.TRADES, "131", "5"),
    (Measure.WINNERS, "50.4", "1.5"),  #: 66 of the 131
    (Measure.MEAN_GAIN, "1.11", "0.05"),
    (Measure.DRAWDOWN, "38.7", "3"),  #: April 1999 to August 2002, inside these years
)


def test_supertrend_waits_for_the_figure_counted_from_its_published_trades() -> None:
    """The figure is on file number by number with its page, market and years, labelled second
    hand, its record keeps the page's own totals, and no verdict comes before its reproduction."""
    kept = [figure for figure in reproduce.FIGURES if figure.strategy == RULE]
    assert len(kept) == 1, "Supertrend has no printed figure on file"
    (figure,) = kept
    assert [(s.measure, s.value, s.within) for s in figure.stated] == [
        (measure, Decimal(value), Decimal(near)) for measure, value, near in COUNTED
    ]
    #: the index with its own highs and lows, which the rule's range needs, price alone
    assert (figure.line.symbol, figure.line.venue) == ("^GSPC", "US")
    assert (figure.start, figure.end) == (date(1994, 1, 1), date(2024, 12, 31))
    assert (figure.fill, figure.cash, figure.held) == (Fill.NEXT_CLOSE, None, False)
    assert (figure.warm, figure.signal) == (None, None)
    assert figure.hand is Hand.SECOND, "another man's run of Seban's rule, and labelled so"
    record = TESTED[RULE]
    assert record.page == PAGE and PAGE in figure.source and record.candidate
    (printed,) = SECONDARY[RULE]
    assert printed.page == PAGE and printed.figures["TRADES"] == Decimal(207)
    assert printed.figures["DRAWDOWN"] == Decimal("38.7")
    for word in ("207", "92", "38.7", "1980", "2026"):
        assert word in record.said(), word
    with pytest.raises(ValueError, match="no verdict before its published result"):
        reproduce.settled(RULE, ())
