"""The ladder's parts: the one door a rule's reproductions read their bars through."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import ladder_parts, reproduce, shiller
from lab.bills import RATE_LINE
from lab.published import Case
from lab.reproduce import Figure, Fill, Hand, Measure, Stated


def test_a_figure_naming_cash_is_handed_its_bills_bars_through_the_ladders_door(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: Faber's cash earned bills (R-RUNGS-57): a figure naming the bills line is handed that
    #: line's bars from the same door as its market's, so its pound out of the market earns
    #: their rate; never "cash line USBILL, and 0 cash bars handed" for every Faber cell
    closes = Case("", tuple(Decimal(c) for c in (*[10] * 11, 12, 13, 14, 8, 7)), ()).bars()
    months = tuple(
        replace(b, day=date(2020 + n // 12, n % 12 + 1, 1)) for n, b in enumerate(closes)
    )
    rates = tuple(replace(bar, close=Decimal(n)) for n, bar in enumerate(months))
    cagr = (Stated(Measure.CAGR, Decimal(0), Decimal(999)),)
    span = (months[0].day, months[-1].day, Fill.CLOSE, cagr, Hand.AUTHOR)
    faber = Figure("faber_tactical", "Faber", shiller.LINE, *span, monthly=True, cash=RATE_LINE)
    monkeypatch.setattr(reproduce, "FIGURES", (faber,))
    asked: list[Line] = []

    def door(line: Line) -> Sequence[Bar]:
        asked.append(line)
        return {shiller.LINE: months, RATE_LINE: rates}[line]

    (made,) = ladder_parts._made("faber_tactical", {}, door)
    (idle,) = reproduce.reproduce(replace(faber, cash=None), months).found
    assert asked == [shiller.LINE, RATE_LINE]
    assert made == reproduce.reproduce(faber, months, cash=rates)
    assert made.found[0].measured > idle.measured
