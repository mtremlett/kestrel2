"""The ladder's parts: the one door a rule's reproductions read their bars through."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from desk import keeper, lines
from desk.lines import Line
from desk.store import Bar
from lab import history_bars, ladder_parts, market, reproduce, shiller, trials, verdict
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
    passes = ("_reproduced", "_folded", "stress_answer", "shuffled", "_plateaued")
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


def _bar(year: int) -> Bar:
    one = Decimal(1)
    return Bar(date(year, 1, 5), one, one, one, one, 0)


@pytest.mark.parametrize("stale", [True, False])
def test_a_cell_whose_market_is_stale_starts_from_its_own_first_bar(stale: bool) -> None:
    #: `_resolve` (#2293): a market the keeper calls stale leaves the cell at its own (here its
    #: proxy's) first bar with its own bars, the refusal named where the market is judged; a fresh
    #: market still moves the start to its later first bar
    own, beside = (_bar(2020),), (_bar(2021),)
    line = next(x for x in lines.LINES if x.venue == "LSE" and x.symbol not in ("ISF", "VUAG"))
    isf = market.line_for("ISF")

    def door(asked: Line) -> Sequence[Bar]:
        if asked == isf and stale:
            raise keeper.Stale("ISF never refreshed")
        return {line: own, isf: beside}[asked]

    start = Cell("breakout_20_10", line, date(2015, 1, 1), date(2022, 1, 1))
    cell, got, proxy = ladder_parts._resolve(start, door)
    assert (cell.line, proxy, got) == (line, None, own)
    assert cell.start == (date(2020, 1, 5) if stale else date(2021, 1, 5))


def _line(n: int, places: int, seed: int) -> list[Bar]:
    def price(i: int, k: int) -> Decimal:
        return Decimal(seed + i * k % 997).scaleb(-places)

    return [
        Bar(date.fromordinal(730000 + i), price(i, 1), price(i, 2), price(i, 3), price(i, 4), i)
        for i in range(n)
    ]


def test_a_rules_pool_holds_its_bars_packed_and_gives_the_same_rows() -> None:
    import tracemalloc

    held = packed = 0
    for seed in range(50):
        tracemalloc.start()
        own = _line(4500, 2, seed)
        held += tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        before = tracemalloc.get_traced_memory()[0]
        pool = ladder_parts.pack(own)
        packed += tracemalloc.get_traced_memory()[0] - before
        tracemalloc.stop()
        assert isinstance(pool, ladder_parts.Packed) and len(pool) == len(own)
        assert list(pool) == own and pool[7] == own[7] and pool[2:5] == own[2:5]
        assert [str(b.close) for b in pool] == [str(b.close) for b in own]  #: to the last digit
    assert packed * 5 < held
    mixed = [*_line(3, 2, 1), *_line(3, 3, 1)]
    assert (
        ladder_parts.pack(mixed) is mixed
    )  #: prices not at one count of decimals stay as they are
    assert ladder_parts.pack([]) == []


def test_a_line_whose_first_rung_cannot_be_read_faults_its_slice_by_name_and_no_cell_is_judged_one_line_short(  # noqa: E501 - the card's named check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    #: `_pool`: a line short of history is left out and the others judged; one whose first rung
    #: refuses its read faults the slice, naming the line, and no pool is kept
    one, two = [x for x in lines.LINES if x.venue == "LSE" and x.symbol not in ("ISF", "VUAG")][:2]
    rule = "breakout_20_10"
    todo = [Cell(rule, x, date(2015, 1, 1), date(2022, 1, 1)) for x in (one, two)]
    trials.start(tmp_path / "set.trials.jsonl")
    shared = ladder_parts.Shared(todo, tmp_path, behind={rule: ()})
    bad: dict[str, Exception] = {}

    def ready(c: Cell, *_: object) -> object:
        if c.line == one and bad:
            raise bad["error"]
        return SimpleNamespace(refused=True)

    monkeypatch.setattr(verdict, "ready", ready)
    door = lambda *_: (_bar(2020),)  # noqa: E731
    bad["error"] = PermissionError("denied: .first")
    with pytest.raises(OSError, match=one.symbol):
        ladder_parts._pool(rule, shared, door, {})
    assert rule not in shared.pools
    bad["error"] = ValueError("too young")
    pool = ladder_parts._pool(rule, shared, door, {})
    assert [c.line for c in pool.firsts] == [two]


def test_a_line_too_new_or_refused_for_its_bars_waits_and_never_withholds_a_sets_table() -> None:
    """EPON, 12 Dec: 1,173 lines too new and 442 part in dollars, of 39,300, no fault of the judging
    (verdict.TooYoung says so), passed the 1% that withholds a table. They are counted aloud, and
    an error of any other kind is still a fault."""
    judged: verdict.Row = {"rungs": {"first": ["WEAK", ""]}}
    waits: list[verdict.Row] = [
        {"error": f"{type(why).__name__}: {why}"}
        for why in (verdict.TooYoung("ARES: 233 bars"), verdict.UnitStep("TSCO: a step"))
    ]
    said, shown = ladder_parts.faults([judged] * 90 + waits * 5)
    assert shown and said == ["WAITS: 10 of 100 cells wait on their bars: TooYoung: ARES: 233 bars"]
    broke: verdict.Row = {"error": "ValueError: a line like TooYoung: it is not"}
    said, shown = ladder_parts.faults([judged] * 90 + waits * 5 + [broke])
    assert not shown and said[-1] == "NOT PUBLISHED: 1 of 91 cells FAULT, 90 judged"
    assert not ladder_parts.faults(waits)[1], "a pass that judged nothing is never published"


def test_a_figure_counted_on_prices_as_traded_is_made_from_them_at_every_cell(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: root-blocker row 773: Double 7 is marked traded, and every cell made it from the
    #: dividend-added series; a traded figure is made from the prices as traded, or refused
    closes = Case("", tuple(Decimal(c) for c in (*[10] * 11, 12, 13, 14, 8, 7)), ()).bars()
    months = tuple(
        replace(b, day=date(2020 + n // 12, n % 12 + 1, 1)) for n, b in enumerate(closes)
    )
    added = tuple(replace(bar, close=bar.close + Decimal(5)) for bar in months)
    cagr = (Stated(Measure.CAGR, Decimal(0), Decimal(999)),)
    span = (months[0].day, months[-1].day, Fill.CLOSE, cagr, Hand.AUTHOR)
    faber = Figure("faber_tactical", "Faber", shiller.LINE, *span, monthly=True, traded=True)
    monkeypatch.setattr(reproduce, "FIGURES", (faber,))
    asked: list[str] = []

    class Door(history_bars.Daily):
        def __init__(self) -> None:  #: no store: the two series are planted
            pass

        def __call__(self, _line: Line) -> Sequence[Bar]:
            asked.append("added")
            return added

        def traded(self, _line: Line) -> Sequence[Bar]:
            asked.append("traded")
            return months

    (made,) = ladder_parts._made("faber_tactical", {}, Door())
    assert asked == ["traded"]
    assert made == reproduce.reproduce(faber, months)
    assert made != reproduce.reproduce(faber, added)
    with pytest.raises(
        keeper.Stale, match="faber_tactical: SPXTR: no bars are held as traded; its author"
    ):
        ladder_parts._made("faber_tactical", {}, lambda _line: added)
