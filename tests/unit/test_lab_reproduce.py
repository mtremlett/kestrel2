"""The author's own result: a rule run on the author's market over the author's period, counted
as the author counted, and set beside the figure the author printed."""

from __future__ import annotations

import importlib
import json
import operator
import re
import sys
from collections import Counter
from collections.abc import Callable, MutableMapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal, localcontext
from itertools import accumulate
from pathlib import Path
from typing import cast

import pytest
from test_lab_rung import _walk

import lab
from desk import bars as store
from desk import keeper, lines, venues
from desk.lines import LINES, Line
from desk.orders import Settings
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import (
    batch,
    cell,
    history_bars,
    ladder,
    ladder_parts,
    ladder_table,
    published,
    reproduce,
    rung,
    shiller,
    trials,
    verdict,
)
from lab.bills import RATE_LINE
from lab.cell import Cell
from lab.ladder_set_epon import EPON
from lab.published import Case, Published
from lab.published_epon import EPONYMOUS_PUBLISHED, TESTED
from lab.reproduce import Figure, Fill, Found, Hand, Measure, Reproduction, Stated
from lab.rung import Answer

AAPL = next(line for line in LINES if line.symbol == "AAPL")

VUSA = next(line for line in LINES if line.symbol == "VUSA")
#: The Turtles' rule, by hand (highs and lows half a point either side of each close): bar
#: 20's 11 clears the highs of 10.5 and buys; ten days at 20 put the lows at 19.5, so bar 31's
#: 19 sells; bar 32's 25 clears 20.5 and buys; bar 33's 18 is under bar 31's low of 18.5 and
#: sells. Filled at the close: 11 to 19 and 25 to 18, +72.72...% and -28%, one winner of two.
#: Filled at the next open (each bar opens on its close): 20 to 25 and 18 to 18, +25% and 0%.
#: In points of the price, as Connors prints a test: 8 - 7 = 1 at the close, 5 + 0 at the open.
CLOSES = (*[10] * 20, 11, *[20] * 10, 19, 25, 18, 18)
DAYS = venues.sessions("LSE", date(2020, 1, 2), date(2020, 2, 19))


def _bars() -> tuple[Bar, ...]:
    made = Case("", tuple(Decimal(c) for c in CLOSES), ()).bars()
    return tuple(replace(bar, day=day) for bar, day in zip(made, DAYS, strict=True))


def _figure(fill: Fill, *stated: tuple[Measure, str, str]) -> Figure:
    numbers = tuple(Stated(m, Decimal(value), Decimal(within)) for m, value, within in stated)
    source = ("breakout_20_10", "a planted author", VUSA, DAYS[0], DAYS[-1])
    return Figure(*source, fill, numbers, Hand.AUTHOR)


def _faber() -> tuple[Figure, tuple[Bar, ...]]:
    """Faber's rule on a market of a bar a month from January 2020, each on its month's first
    day: bought at December's 12 (the 11th month's close), sold at March 2021's 8, one trade."""
    closes = Case("", tuple(Decimal(c) for c in (*[10] * 11, 12, 13, 14, 8, 7)), ()).bars()
    months = tuple(
        replace(bar, day=date(2020 + n // 12, n % 12 + 1, 1)) for n, bar in enumerate(closes)
    )
    first, last = months[0].day, months[-1].day
    trades = (Stated(Measure.TRADES, Decimal(1), Decimal(0)),)
    figure = ("faber_tactical", "Faber", shiller.LINE, first, last, Fill.CLOSE, trades, Hand.AUTHOR)
    return Figure(*figure, monthly=True), months


AT_CLOSE = (
    (Measure.TRADES, "2", "0"),
    (Measure.WINNERS, "50", "0"),
    (Measure.MEAN_GAIN, "22.36", "0.01"),  #: half of 72.72...% less 28% is 22.3636...%
    (Measure.NET_POINTS, "1", "0"),
)


def test_the_authors_own_figure_is_reproduced_counted_as_the_author_counted() -> None:
    bars = _bars()
    made = reproduce.reproduce(_figure(Fill.CLOSE, *AT_CLOSE), bars)
    measured = [str(round(found.measured, 6)) for found in made.found]
    assert made.reproduced and measured == ["2.000000", "50.000000", "22.363636", "1.000000"]
    kept = cell.key(made.key.cell, bars).rung("lab.reproduce")
    assert made.key == kept, "the code, this module's too, and the bars that made it"
    #: an eponymous rule's author prints one pound's path: 20/11 at its high, 19/11 x 18/25 at
    #: the end 48 days on, a fall of 31.6% from the high, and in the market at 12 closes of 35
    pound = ((Measure.CAGR, "425.48", ".01"), (Measure.DRAWDOWN, "31.6", ".000001"))
    assert reproduce.reproduce(
        _figure(Fill.CLOSE, *pound, (Measure.INVESTED, "34.29", ".01")), bars
    ).reproduced
    #: history before the period warms the rule, and a trade belongs to the period it was
    #: bought in: from bar 21 the second trade alone is the author's
    later = replace(_figure(Fill.CLOSE, (Measure.MEAN_GAIN, "-28", "0")), start=DAYS[21])
    assert reproduce.reproduce(later, bars).reproduced
    #: the same rule filled a day later is another result: the author's way of counting is
    #: part of the figure, and the same figure is not reproduced by it
    late = reproduce.reproduce(_figure(Fill.NEXT_OPEN, *AT_CLOSE), bars)
    out = [(Decimal(2), True), (Decimal(50), True), (Decimal("12.5"), False), (Decimal(5), False)]
    assert [(f.measured, f.same) for f in late.found] == out
    assert not late.reproduced
    at_open = (Measure.MEAN_GAIN, "12.5", "0")
    assert reproduce.reproduce(_figure(Fill.NEXT_OPEN, at_open), bars).reproduced
    #: a trade whose sale has no bar to fill on is not counted: the last bar taken away, the
    #: second trade's sale at the next open is gone, and one trade of +25% is left
    early = replace(_figure(Fill.NEXT_OPEN, at_open), end=DAYS[-2])
    (short,) = reproduce.reproduce(early, bars[:-1]).found
    assert (short.measured, short.same) == (Decimal(25), False)
    #: an author's averages warm on his market's first day: the market from bar 20 alone, warmed
    #: by a line at twice its price before that day, scaled to it, is the whole market again
    two = [
        replace(b, open=2 * b.open, high=2 * b.high, low=2 * b.low, close=2 * b.close) for b in bars
    ]
    warmed = replace(_figure(Fill.CLOSE, *AT_CLOSE), start=DAYS[20], warm=AAPL)
    assert reproduce.reproduce(warmed, bars[20:], two).reproduced
    with pytest.raises(ValueError, match="no trade"):  #: unwarmed, no 20 days to break out of
        reproduce.reproduce(replace(warmed, warm=None), bars[20:])
    for wrong, warm in ((warmed, ()), (replace(warmed, warm=None), two), (warmed, two[21:])):
        with pytest.raises(ValueError, match="warm"):
            reproduce.reproduce(wrong, bars[20:], warm)
    with pytest.raises(ValueError, match="5 days of VUSA"):  #: warm bars never stand in for it
        reproduce.reproduce(warmed, bars[25:], two)


def test_a_figure_is_missed_by_a_hair_and_met_on_its_edge() -> None:
    bars = _bars()
    for stated, same in (("12.39", False), ("12.4", True), ("12.6", True), ("12.61", False)):
        figure = _figure(Fill.NEXT_OPEN, (Measure.MEAN_GAIN, stated, "0.1"))
        assert reproduce.reproduce(figure, bars).reproduced is same, stated
    #: sources that disagree: the same is anywhere in the range they give, its ends included,
    #: and nowhere outside it; a range given upside down is no range
    ranges = (("12.5", "14", True), ("11", "12.5", True), ("12.51", "14", False))
    for low, high, same in (*ranges, ("11", "12.49", False)):
        between = Stated.between(Measure.MEAN_GAIN, Decimal(low), Decimal(high))
        ranged = replace(figure, stated=(between,), hand=Hand.SECOND)
        assert reproduce.reproduce(ranged, bars).reproduced is same, (low, high)
    for low, high in (("3", "2"), ("-Infinity", "Infinity")):
        with pytest.raises(ValueError, match=f"no range runs from {low} to {high}"):
            Stated.between(Measure.TRADES, Decimal(low), Decimal(high))
    #: one number out is the whole figure out
    out = _figure(Fill.CLOSE, (Measure.TRADES, "3", "0"), (Measure.WINNERS, "50", "0"))
    assert not reproduce.reproduce(out, bars).reproduced
    #: RUNGS' rule (4 Dec): Double 7's on SPY unwarmed made 140 trades of the book's 153, every
    #: return inside its nearness: one number out, not reproduced; warmed by the index, all in
    (seven,) = (kept for kept in reproduce.FIGURES if kept.strategy == "connors_double_7")
    for made, count in (("140 80 0.85 116.28", False), ("153 80.39 0.84 120.53", True)):
        found = (Found(s, Decimal(m)) for s, m in zip(seven.stated, made.split(), strict=True))
        assert [f.same for f in found] == [count, True, True, True], made


def test_nothing_is_called_a_reproduction_that_could_not_be_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bars, figure = _bars(), _figure(Fill.CLOSE, *AT_CLOSE)
    #: the author's market, whole: a session with no bar is refused, in the period or in the
    #: history that warms the rule before it, and so is a bar on a day that is no session
    saturday = replace(bars[21], day=date(2020, 2, 1))
    for holed, day in (
        (bars[:25] + bars[26:], DAYS[25]),
        (bars[:5] + bars[6:], DAYS[5]),
        (bars[:22] + (saturday,) + bars[22:], saturday.day),
    ):
        with pytest.raises(ValueError, match=f"1 days of VUSA.*the first {day}"):
            reproduce.reproduce(replace(figure, start=DAYS[20]), holed)
    #: no trade in the author's period is nothing to set beside the figure
    with pytest.raises(ValueError, match="no trade"):
        reproduce.reproduce(replace(figure, end=DAYS[19]), bars)
    #: a figure is an author's, with its numbers and how near is the same, fixed beforehand
    for wrong, why in (
        ({"source": " "}, "nobody's"),
        ({"stated": ()}, "states no number"),
        ({"stated": figure.stated[:1] * 2}, "twice"),
        ({"stated": (Stated(Measure.TRADES, Decimal(2), Decimal(-1)),)}, "nearer than"),
        ({"stated": (Stated(Measure.TRADES, Decimal(2), Decimal("Infinity")),)}, "no number"),
        ({"strategy": "a rule of no author"}, "no published rule"),
    ):
        with pytest.raises(ValueError, match=why):
            replace(figure, **wrong)
    assert replace(figure, strategy="faber_tactical").strategy  #: an eponymous rule is on file
    #: a market of a bar a month (Faber's, R-RUNGS-56): its calendar is every month, each bar on
    #: its first day; a month with no bar is refused by its date, and so is a daily reading of it
    faber, months = _faber()
    assert reproduce.reproduce(faber, months).reproduced
    for unread, held, day in (
        (faber, months[:13] + months[14:], months[13].day),
        (replace(faber, monthly=False), months, months[0].day),
    ):
        with pytest.raises(ValueError, match=f"days of SPXTR.*the first {day}"):
            reproduce.reproduce(unread, held)
    #: every figure on file is of a rule on file; and code that is not the published rule
    #: reproduces nothing
    on_file = {*published.PUBLISHED, *EPONYMOUS_PUBLISHED}
    assert all(kept.strategy in on_file for kept in reproduce.FIGURES)
    monkeypatch.delitem(cast(MutableMapping[str, Published], published.PUBLISHED), figure.strategy)
    published.proven.cache_clear()
    with pytest.raises(ValueError, match="no published rule on file"):
        reproduce.reproduce(figure, bars)


def test_every_published_rule_reproduces_its_authors_figure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No verdict on a rule with a figure on file before it is reproduced, at every door that
    judges it (the rung, and the ladder's stress rung); behind its reproduction, judged."""
    bars, figure = _bars(), _figure(Fill.CLOSE, *AT_CLOSE)
    record = cell.run(Cell(figure.strategy, VUSA, DAYS[0], DAYS[-1]), bars)

    def judge(*made: Reproduction) -> rung.Verdict:
        return rung.judge(record, bars, Settings(Decimal(10_000)), {}, made)

    made = reproduce.reproduce(figure, bars)
    #: no figure on file: judged, the verdict saying no author's result stands behind it; and
    #: a reproduction of a figure that is not on file stands behind nothing
    assert judge().reproduced == ()
    with pytest.raises(ValueError, match="a planted author is no figure on file for it"):
        judge(made)
    #: the figure on file: no verdict before it is reproduced, at either door of the rung
    monkeypatch.setattr(reproduce, "FIGURES", (figure,))
    with pytest.raises(ValueError, match="no verdict before its published.*a planted author"):
        judge()
    with pytest.raises(ValueError, match="no verdict before its published.*a planted author"):
        rung.verdict(record.key, ())
    with pytest.raises(ValueError, match="no verdict before"):  #: said before any price is missed
        dollars = Cell(figure.strategy, AAPL, DAYS[0], DAYS[-1])
        rung.judge(cell.run(dollars, bars), bars, Settings(Decimal(10_000)), {})
    assert judge(made, made).reproduced == (made,)
    assert rung.verdict(record.key, (), (made,)).reproduced == (made,)
    whole = Cell(figure.strategy, VUSA, DAYS[0], DAYS[-1])
    for held, waits in (((), True), ((made,), False)):
        stressed = verdict.stress_answer([(whole, bars)], Settings(Decimal(10_000)), {}, held)
        assert ("no verdict before" in stressed[1]) is waits, stressed
    #: one made by other code than this, or over another period, is no reproduction of it;
    #: nor is one that leaves a stated number out, or moves how near is the same
    elsewhere = replace(made.key, cell=Cell("breakout_20_10", VUSA, *DAYS[1:3]))
    for key in (replace(made.key, code="older"), elsewhere):
        with pytest.raises(ValueError, match="another market or period.*or by other code"):
            judge(replace(made, key=key))
    wide = replace(made.found[2], stated=replace(made.found[2].stated, within=Decimal(99)))
    for found in ((), made.found[:2], (*made.found[:2], wide)):
        with pytest.raises(ValueError, match="not the figure's numbers"):
            replace(made, found=found)
    #: a rule of another author waits for nothing of this one's, and is not helped by it
    other = cell.run(Cell("rsi2_pullback", VUSA, DAYS[0], DAYS[-1]), bars)
    assert rung.judge(other, bars, Settings(Decimal(10_000)), {}).reproduced == ()
    with pytest.raises(ValueError, match="rsi2_pullback: a planted author is no figure on file"):
        rung.judge(other, bars, Settings(Decimal(10_000)), {}, (made,))
    #: a figure the code misses holds the rule up, each number out named; and every figure
    #: on file is waited for, not the first alone
    missed = reproduce.reproduce(_figure(Fill.NEXT_OPEN, *AT_CLOSE), bars)
    monkeypatch.setattr(reproduce, "FIGURES", (figure, missed.figure))
    assert re.search(r"12.5\d* against the author's 22.36, missed by", reproduce.missed([missed]))
    assert judge(made, missed).reproduced == (made, missed)
    with pytest.raises(ValueError, match="no verdict before"):
        judge(made)
    #: a replication standing in for the author is waited for alike, the verdict carries
    #: whose result stands behind it, and a number missed is called the replication's
    second, astray = (replace(one.figure, hand=Hand.SECOND) for one in (made, missed))
    monkeypatch.setattr(reproduce, "FIGURES", (second,))
    with pytest.raises(ValueError, match="no verdict before"):
        judge()
    (behind,) = judge(reproduce.reproduce(second, bars)).reproduced
    assert behind.figure.hand is Hand.SECOND
    with pytest.raises(ValueError, match="a planted author is no figure on file"):
        judge(made)  #: the author's own is not the replication on file
    monkeypatch.setattr(reproduce, "FIGURES", (astray,))
    assert "against the replication's 22.36" in reproduce.missed(
        [reproduce.reproduce(astray, bars)]
    )


def test_a_rule_with_no_figure_is_judged_on_determinism_and_a_planted_coin_fails_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: seat 215's ruling (26 Nov): no author's figure, so the cell is run again on the same bars,
    #: code and seed, and passes only on the identical verdict; the verdict names the form
    isf = next(line for line in LINES if line.symbol == "ISF")
    own = _walk(3, 0.004, 0.004, days=3100)[-2400:]
    c = Cell("breakout_20_10", isf, own[0].day, own[-1].day)
    first = verdict.ready(c, own, {}, ())
    assert first.trades, "a verdict with trades to differ in"
    said, why = verdict._determined(c, own, {}, first)
    assert said is Answer.PASS and why.startswith(f"{verdict.DETERMINED}: run again"), why
    assert f"the identical verdict, {len(first.trades)} trades" in why
    run, runs = cell.run, [0]

    def coin(c: Cell, bars: Sequence[Bar]) -> cell.Record:  #: planted: a trade lost every other run
        runs[0] += 1
        made = run(c, bars)
        return replace(made, trades=made.trades[:-1]) if runs[0] % 2 else made

    monkeypatch.setattr(cell, "run", coin)
    said, why = verdict._determined(c, own, {}, first)
    assert said is Answer.FAIL and why.startswith(f"{verdict.DETERMINED}: run again"), why
    assert f"another verdict, {len(first.trades) - 1} trades" in why


def test_a_rule_whose_authors_test_binds_waits_for_its_figure_never_for_determinism(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: the blind review's finding (26 Nov): determinism stands in only where no author's test
    #: binds; Faber's binds (`published_epon.TESTED`), so with no figure on file it stays UNRUN
    monkeypatch.setattr(reproduce, "FIGURES", ())
    isf = next(line for line in LINES if line.symbol == "ISF")
    own = _walk(3, 0.004, 0.004, days=3100)[-2400:]
    c = Cell("faber_tactical", isf, own[0].day, own[-1].day)
    assert verdict._reproduced(c, own, {}, verdict.ready(c, own, {}, ()), ()) is None


def test_a_cell_counts_behind_an_authors_result_only_when_it_reproduced_one() -> None:
    """The run's line counts a cell 'behind an author's result' by its reproduction, never by a
    reproduce rung judged on determinism, which no author's figure stands behind."""
    determined = {"every": True, "rungs": {"reproduce": ["PASS", verdict.DETERMINED]}}
    made = determined | {"reproduction": ["reproduced: the author's result"]}
    tally: Counter[str] = Counter()
    for row in (determined, made):
        ladder_parts._count(tally, cast(verdict.Row, row), None)
    assert (tally["every"], tally["behind"]) == (2, 1)


def test_a_pound_out_of_the_market_earns_the_bills_rate_month_by_month() -> None:
    #: Faber's cash earned bills (R-RUNGS-57): a month out of the market grows the pound by a
    #: twelfth of that month's rate, read from the one bills line; a month in it, by the market
    #: alone. Month n's rate planted at n% a year: bar n, dated month n's first day, is its last
    #: close, so the cash held to it is held through month n: out to each close to December's,
    #: and from March's to April's
    faber, months = _faber()
    cagr = replace(faber, stated=(Stated(Measure.CAGR, Decimal(0), Decimal(999)),))
    rates = tuple(replace(bar, close=Decimal(n)) for n, bar in enumerate(months))
    with localcontext(ARITHMETIC):
        level = Decimal(8) / 12
        for n in (*range(1, 12), 15):  #: each step to bar n's close out of the market
            level *= 1 + Decimal(n) / 1200
        grown = 100 * (level ** (Decimal("365.25") / 456) - 1)  #: 456 days, January to April
        (idle,) = reproduce.reproduce(cagr, months).found  #: no cash line: cash earns nothing
        (paid,) = reproduce.reproduce(replace(cagr, cash=RATE_LINE), months, cash=rates).found
    assert round(idle.measured, 4) == Decimal("-27.7308")  #: 8/12 a year at nothing
    assert round(paid.measured, 12) == round(grown, 12) and paid.measured > idle.measured
    #: a month the bills line lacks is refused by its name, never taken as nothing; cash bars
    #: with no cash line named, or a cash line with none handed, or another line, are refused
    with pytest.raises(ValueError, match="no rate for May 2020"):
        reproduce.reproduce(replace(cagr, cash=RATE_LINE), months, cash=rates[:4] + rates[5:])
    for wrong, cash, why in (
        (cagr, rates, "cash"),
        (replace(cagr, cash=RATE_LINE), (), "cash"),
        (replace(cagr, cash=RATE_LINE), rates + rates[:1], "a month twice"),
    ):
        with pytest.raises(ValueError, match=why):
            reproduce.reproduce(wrong, months, cash=cash)
    with pytest.raises(ValueError, match=f"{shiller.LINE.symbol} is not the bills line"):
        reproduce.reproduce(replace(cagr, cash=shiller.LINE), months, cash=rates)
    #: a market of a bar a day: each day after a close, to the next close's, earns its own
    #: month's share. From 31 January's close, 3 February's is three February days, none of
    #: January's; at a hundredth a day, three steps of three days out of the market and nine of one
    bars, days = _bars(), (date(2020, 1, 1), date(2020, 2, 1))
    daily = replace(_figure(Fill.CLOSE, (Measure.CAGR, "0", "999")), start=DAYS[21])
    (still,) = reproduce.reproduce(daily, bars).found
    with localcontext(ARITHMETIC):
        years = Decimal(19) / Decimal("365.25")  #: 31 January to 19 February
        for jan, feb, grows in ((372, 0, 1), (0, 348, Decimal("1.03") ** 3 * Decimal("1.01") ** 9)):
            month = tuple(
                replace(bars[0], day=d, close=Decimal(c))
                for d, c in zip(days, (jan, feb), strict=True)
            )
            (found,) = reproduce.reproduce(replace(daily, cash=RATE_LINE), bars, cash=month).found
            ratio = ((100 + found.measured) / (100 + still.measured)) ** years
            assert round(ratio, 12) == round(grows, 12), (jan, feb)


def test_fabers_figure_is_on_file_word_for_word_and_a_planted_month_line_meets_it() -> None:
    #: Faber's own (BT-15, R-RUNGS-37/38/56/57): month-end closes 1901 to 2012, never Shiller's
    #: averages (O398), cash earning bills, each number word for word as `published_epon` has it
    (faber,) = (kept for kept in reproduce.FIGURES if kept.strategy == "faber_tactical")
    assert TESTED["faber_tactical"].page in faber.source and faber.hand is Hand.AUTHOR
    told = (faber.line, faber.cash, faber.fill, faber.monthly, faber.start, faber.end)
    assert told == (shiller.MONTH_END_LINE, RATE_LINE, Fill.CLOSE, True, *DAYS_1901_2012)
    near = [(s.measure, f"{s.value}%", s.within) for s in faber.stated]
    assert near == list(FABERS_NUMBERS)
    assert all(said in TESTED["faber_tactical"].numbers for _, said, _ in near)
    #: planted: ten months at 100, 400 up 1.1% a month, one month's fall, 390 down 0.1% out of
    #: the market earning 4% a year, up again to the last month's 15% fall, sold: 10.09% a year,
    #: 70.09% invested, the fall the drawdown: 50.29% met, 53.28% just in, 53.30% a hair out
    for fall, met in (("0.4971", True), ("0.4672", True), ("0.4670", False)):
        steps = (*["1"] * 9, *["1.011"] * 400, fall, *["0.999"] * 390, *["1.011"] * 542, "0.85")
        closes = accumulate(map(Decimal, steps), operator.mul, initial=Decimal(100))
        bars = Case("", tuple(closes), ()).bars()
        months = [replace(b, day=date(1901 + n // 12, n % 12 + 1, 1)) for n, b in enumerate(bars)]
        rates = tuple(replace(bar, close=Decimal(4)) for bar in months)
        made = reproduce.reproduce(faber, months, cash=rates)
        assert made.reproduced is met, (fall, [f.measured for f in made.found])
    out = [Decimal(n) for n in "10.03 53.30 70.09".split()]  #: the hair out, its numbers named
    assert [round(f.measured, 2) for f in made.found] == out


def test_fabers_fall_is_the_one_his_own_table_prints() -> None:
    """Figure 7 of the February 2013 update prints timing's MaxDD as -50.29%; the 42.24% of a
    sentence a page on is not that table's. The nearness stays the 3 fixed before any run."""
    (faber,) = (kept for kept in reproduce.FIGURES if kept.strategy == "faber_tactical")
    (fall,) = (s for s in faber.stated if s.measure is Measure.DRAWDOWN)
    assert (fall.value, fall.within) == (Decimal("50.29"), Decimal(3))
    assert "-50.29%" in TESTED["faber_tactical"].numbers
    #: a fall inside three of his table's is his, one a hair outside is not, on either side
    for made, same in (("50.44", True), ("47.29", True), ("47.28", False), ("53.30", False)):
        assert Found(fall, Decimal(made)).same is same, made


def test_connors_rsi2_is_held_to_its_replications_printed_split_before_2009() -> None:
    """Empirica Lab's own split of its RSI-2 test on SPY, 29 January 1993 to the end of 2008: the
    part of its period that needs no day of the sealed last year. Each nearness is the one already
    on file for the same measure: Double 7's for the trades, Faber's for the fall."""
    (rsi2,) = (kept for kept in reproduce.FIGURES if kept.strategy == "connors_rsi2")
    assert rsi2.hand is Hand.SECOND and TESTED["connors_rsi2"].page in rsi2.source
    told = (rsi2.line.symbol, rsi2.start, rsi2.end, rsi2.fill, rsi2.traded, rsi2.warm)
    assert told == ("SPY", date(1993, 1, 29), date(2008, 12, 31), Fill.CLOSE, False, None)
    assert [(s.measure, str(s.value)) for s in rsi2.stated] == [
        (Measure.TRADES, "116"),
        (Measure.WINNERS, "81"),
        (Measure.MEAN_GAIN, "0.79"),
        (Measure.DRAWDOWN, "7.0"),
    ]
    filed = {
        s.measure: s.within for f in _named("connors_double_7", "faber_tactical") for s in f.stated
    }
    assert all(s.within == filed[s.measure] for s in rsi2.stated)


DAYS_1901_2012 = (date(1901, 1, 1), date(2012, 12, 1))


def _named(*rules: str) -> list[Figure]:
    return [f for f in reproduce.FIGURES if f.strategy in rules]


FABERS_NUMBERS = (  #: each as printed, with how near is the same, fixed before any run
    (Measure.CAGR, "10.18%", Decimal("0.5")),
    (Measure.DRAWDOWN, "50.29%", Decimal(3)),
    (Measure.INVESTED, "70%", Decimal(5)),
)


def test_the_reproduction_finds_spy_held_only_among_the_reference_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SPY out of the traded lines, read as a reference series only, is still Connors' figure's
    line, the reproduction imported afresh beside it."""
    spy = next(line for line in lines.REFERENCE if line.symbol == "SPY")
    monkeypatch.setattr(lines, "LINES", tuple(x for x in lines.LINES if x not in lines.REFERENCE))
    monkeypatch.delitem(sys.modules, "lab.reproduce", raising=False)
    monkeypatch.setattr(lab, "reproduce", getattr(lab, "reproduce", None), raising=False)
    assert spy == importlib.import_module("lab.reproduce").FIGURES[0].line


def test_the_epon_table_publishes_only_behind_connors_double_7_reproduced_on_spy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """EPON's verified known answer (chat 507, 8 Dec): Connors' Double 7 on SPY, his own figure,
    made afresh from the set's own door, stands behind every EPON table; missed, or its bars not
    held, the table is NOT PUBLISHED, each number named. A planted figure stands in for SPY."""
    (known,) = (f for f in reproduce.FIGURES if f.strategy == reproduce.KNOWN)
    assert (known.strategy, known.line.symbol) == ("connors_double_7", "SPY")
    assert EPON.known and not ladder.FIRST.known  #: a set that names no known answer waits on none
    met, missed = (_figure(fill, *AT_CLOSE) for fill in (Fill.CLOSE, Fill.NEXT_OPEN))
    monkeypatch.setattr(reproduce, "KNOWN", met.strategy)
    table = tmp_path / "ladder" / "sets" / "EPON.md"
    (tmp_path / "ladder").mkdir()
    for plan in (EPON, ladder.FIRST):  #: each set's register begun, its question asked
        trials.start(register := tmp_path / "ladder" / f"{plan.stem}.trials.jsonl")
        trials.ask(register, plan.question)

    def _door(book: dict[Line, tuple[Bar, ...]]) -> Callable[[Line], Sequence[Bar]]:
        def bars(line: Line) -> Sequence[Bar]:
            if line not in book:
                raise keeper.Stale(f"{line.symbol}: no bars are held")
            return book[line]

        return bars

    one = Cell(met.strategy, VUSA, date(2010, 1, 4), date(2010, 1, 29))
    for plan in (EPON, ladder.FIRST):  #: its one cell judged, in each set's results
        (tmp_path / "ladder" / f"{plan.stem}.jsonl").write_text(
            json.dumps({"cell": batch.row(one), "trials": 1, "rungs": {"first": ["WEAK", ""]}})
            + chr(10),
            encoding="utf-8",
        )
    for figure, book, shown in (
        (met, {VUSA: _bars()}, True),
        (missed, {VUSA: _bars()}, False),
        (met, {}, False),
    ):
        monkeypatch.setattr(reproduce, "FIGURES", (figure,))
        judged = ((one,), [met.strategy], ())  #: a set that judged nothing is never published
        said = ladder_table.publish(tmp_path, _door(book), {}, judged, "n", EPON, 1)
        text = table.read_text("utf-8")
        assert ("## NOT PUBLISHED" in text, "NOT PUBLISHED" in said) == (not shown,) * 2, said
        assert ("- reproduced: the author's result, a planted author" in text) is shown
    assert "NOT PUBLISHED: breakout_20_10 not reproduced: VUSA: no bars are held" in said
    first = ladder_table.publish(tmp_path, _door({}), {}, judged, "n", ladder.FIRST, 1)
    assert "NOT PUBLISHED" not in first  #: the first set publishes as it did


def test_double_7_through_the_ladders_door_is_made_on_spys_prices_never_its_total_return(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Connors counted SPY's prices as traded: his figure says so (`Figure.traded`), and the
    known answer made through the ladder's own door reads them, while every cell reads SPY on
    total return. Planted: the dividend paid at bar 33 halves the adjusted bars before it, so its
    18 never falls under bar 31's low and the second trade is still held: one trade, not two."""
    (double_7,) = (f for f in reproduce.FIGURES if f.strategy == reproduce.KNOWN)
    assert double_7.traded and not any(f.traded for f in reproduce.FIGURES if f != double_7)
    spy = next(line for line in lines.REFERENCE if line.symbol == "SPY")
    days = venues.sessions("US", date(2020, 1, 2), date(2020, 3, 31))[: len(CLOSES)]
    plain = [replace(bar, day=day) for bar, day in zip(_bars(), days, strict=True)]
    half = [
        replace(b, open=b.open / 2, high=b.high / 2, low=b.low / 2, close=b.close / 2)
        for b in plain
    ]
    with store.writing(tmp_path / store.LIVE) as opened:
        opened.days(spy, plain)
        opened.days(
            next(a for a in lines.ADJUSTED if a.symbol == f"SPY{lines.TAG}"),
            [*half[:33], *plain[33:]],
        )
    door = history_bars.reader(tmp_path)
    assert [b.close for b in door(spy)][31:] == [
        Decimal("9.5"),
        Decimal("12.5"),
        *(Decimal(18),) * 2,
    ]
    planted = replace(_figure(Fill.CLOSE, *AT_CLOSE), line=spy, start=days[0], end=days[-1])
    monkeypatch.setattr(reproduce, "KNOWN", planted.strategy)
    for traded, made in ((True, "trades 2.00 "), (False, "trades 1.00 ")):
        monkeypatch.setattr(reproduce, "FIGURES", (replace(planted, traded=traded),))
        said, met = ladder_table.known(door)
        assert (made in said, met) == (True, traded), said
    monkeypatch.setattr(reproduce, "FIGURES", (replace(planted, traded=True),))
    said, met = ladder_table.known(lambda line: door(line))  #: no prices as traded: refused
    assert not met and said.endswith("its author counted prices as traded; none here"), said
