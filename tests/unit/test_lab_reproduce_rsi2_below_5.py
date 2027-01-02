"""RSI-2 bought under 5 is held to the numbers its published test printed before any verdict."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from lab import bills, reproduce
from lab.published_epon import SECONDARY
from lab.reproduce import Fill, Hand, Measure
from lab.universe_history import SPX_LINE

PAGE = "https://tradermarkus.com/mean-reversion-trading-strategy/"
#: Markus, TraderMarkus, November 2026, the table "RSI(2) below 5", its column 1989 to 2011,
#: each with how near is the same, fixed on 1 January 2027 before the desk's code was run
PRINTED = (
    (Measure.TRADES, "95", "3"),
    (Measure.WINNERS, "85", "1.5"),
    (Measure.MEAN_GAIN, "0.88", "0.05"),  #: his 0.83, with the 0.05 he took for costs put back
    (Measure.CAGR, "6.8", "0.5"),
    (Measure.DRAWDOWN, "14.2", "3"),
    (Measure.INVESTED, "5.8", "0.5"),
)
#: the record keeps every number exactly as the page prints it, after his cost
AS_PRINTED = {
    "TRADES": Decimal(95),
    "WINNERS": Decimal(85),
    "MEAN_GAIN": Decimal("0.83"),
    "CAGR": Decimal("6.8"),
    "DRAWDOWN": Decimal("14.2"),
    "INVESTED": Decimal("5.8"),
}


def test_rsi2_bought_under_5_waits_for_its_printed_figure() -> None:
    """The figure is on file number by number with its page, market and years, the record of
    replications holds the page's own numbers, and no verdict comes before its reproduction."""
    kept = [figure for figure in reproduce.FIGURES if figure.strategy == "rsi2_pullback"]
    assert len(kept) == 1, "RSI-2 bought under 5 has no printed figure on file"
    (figure,) = kept
    assert [(s.measure, s.value, s.within) for s in figure.stated] == [
        (measure, Decimal(value), Decimal(near)) for measure, value, near in PRINTED
    ]
    assert (figure.line, figure.start, figure.end) == (
        SPX_LINE,
        date(1989, 1, 1),
        date(2011, 12, 31),
    )
    #: he names no fill: ours, at the close; his cash earned bills; the index warms itself
    assert (figure.fill, figure.cash) == (Fill.CLOSE, bills.RATE_LINE)
    assert (figure.warm, figure.signal, figure.held) == (None, None, False)
    assert figure.hand is Hand.SECOND, "another man's run of Connors' rule, and labelled so"
    (record,) = SECONDARY["rsi2_pullback"]
    assert record.page == PAGE and PAGE in figure.source
    assert dict(record.figures) == AS_PRINTED
    with pytest.raises(ValueError, match="no verdict before its published result"):
        reproduce.settled("rsi2_pullback", ())
