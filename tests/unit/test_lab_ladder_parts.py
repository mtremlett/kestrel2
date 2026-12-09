"""The ladder's parts: the one door a rule's reproductions read their bars through."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import ladder_parts, market, reproduce, shiller, verdict
from lab.bills import RATE_LINE
from lab.cell import Cell
from lab.published import Case
from lab.reproduce import Figure, Fill, Hand, Measure, Stated
from lab.rung import Answer, Rung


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


@pytest.mark.parametrize("third", [Answer.DOUBT, Answer.PASS])
def test_a_declared_soft_rungs_weak_counts_in_the_rows_one_answer(
    monkeypatch: pytest.MonkeyPatch, third: Answer
) -> None:
    #: rungs-declared-one-answer (#3477, #3563): hard gates PASS, market THIN and regime DOUBT
    #: go forward; a declared regimes DOUBT is the third WEAK, counted in the row's one answer
    #: (`verdict.answered`, MAX_WEAK), never left out of it to read PASS
    passes = ("_reproduced", "_folded", "_stressed", "shuffled", "_plateaued")
    weak = {"_marketed": Answer.THIN, "_weathered": Answer.DOUBT}
    for name, said in (dict.fromkeys(passes, Answer.PASS) | weak).items():
        monkeypatch.setattr(verdict, name, lambda *_, a=said: (a, ""))
    hard = dict.fromkeys(("first", "luck", "deflated", "yearly"), (Answer.PASS, ""))
    monkeypatch.setattr(verdict, "named", lambda *_: dict(hard))
    monkeypatch.setattr(verdict, "ready", lambda *_: SimpleNamespace(t=Decimal(3), trades=()))
    monkeypatch.setattr(verdict, "_charged", lambda *_: SimpleNamespace(yearly=1.0))
    for name in ("drawdowns", "_held"):
        monkeypatch.setattr(verdict, name, lambda *_: {})
    monkeypatch.setattr(market, "judge", lambda *_: None)
    spy = market.line_for("SPY")
    c = Cell("breakout_20_10", spy, date(2020, 1, 1), date(2021, 1, 1))
    judged = verdict.judge(
        c, (), spy, (), {}, 1, (), lambda: pytest.fail("folds stubbed"), None, None, None
    )
    assert (judged["answer"], judged["every"]) == ("PASS", True), "two WEAK go forward"
    pool = verdict.Pool([], {}, "", False, frozenset(), {})
    regimes = Rung("regimes", "", lambda _: (third, ""))
    done = ladder_parts._declared(judged, pool, c, (), {}, (), ((regimes,), ()), {})
    forward = third is Answer.PASS
    assert (done["answer"], done["every"]) == (("PASS", True) if forward else ("FAIL", False))
