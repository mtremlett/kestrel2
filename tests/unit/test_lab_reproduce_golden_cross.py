"""The golden cross is held to the numbers its published test printed before any verdict on it."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from lab import reproduce
from lab.published_epon import TESTED, Search
from lab.reproduce import Fill, Hand, Measure
from lab.universe_history import SPX_LINE

#: Arthur Hill, StockCharts, June 2016, as his page prints them, each with how near is the same:
#: "10 winners and just 1 loser" is 11 trades, 90.9% of them gained
PRINTED = (
    (Measure.TRADES, "11", "1"),
    (Measure.WINNERS, "90.9", "2"),
    (Measure.CAGR, "8.48", "0.5"),
    (Measure.DRAWDOWN, "20", "3"),
    (Measure.INVESTED, "75", "5"),
)
HIS_WORDS = ("10 winners and just 1 loser", "8.48% annualized", "around -20%", "75% of capital")


def test_the_golden_cross_waits_for_hills_printed_figure() -> None:
    """His figure is on file number by number with its page, market and years, the record of
    printed tests holds the same, and no verdict on the rule comes before its reproduction."""
    kept = [figure for figure in reproduce.FIGURES if figure.strategy == "trend_50_200"]
    assert len(kept) == 1, "the golden cross has no author's figure on file"
    (hill,) = kept
    assert [(s.measure, s.value, s.within) for s in hill.stated] == [
        (measure, Decimal(value), Decimal(near)) for measure, value, near in PRINTED
    ]
    assert (hill.line, hill.start, hill.end) == (SPX_LINE, date(1991, 1, 1), date(2015, 12, 31))
    #: our choices where his page is silent: at the close, cash earning nothing, the index's own
    #: earlier days warming the averages; a position held on the last day is counted
    assert (hill.fill, hill.cash, hill.warm, hill.signal) == (Fill.CLOSE, None, None, None)
    assert hill.held and hill.hand is Hand.AUTHOR
    record = TESTED["trend_50_200"]
    assert record.found is Search.AUTHOR and record.page in hill.source
    assert "arthurhill-2016-06" in record.page and "Hill" in hill.source
    assert all(words in record.numbers for words in HIS_WORDS)
    with pytest.raises(ValueError, match="no verdict before its published result"):
        reproduce.settled("trend_50_200", ())
