"""The ladder's folds rung: each fold judged beside the history before it, verdict on the worst."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest
from test_lab_luck import DAY
from test_lab_rung import AAPL, FREE, POUND, SHAPE, TEN_K, _bars, _walk
from test_lab_rung import line_of

from desk.lines import LINES
from desk.store import Bar
from lab import cell, folds, ladder_preflight, luck, rung
from lab.cell import Cell, Key, Trade
from lab.folds import Fold, Folded
from lab.rung import Answer, Priced, Verdict

VUSA = next(line for line in LINES if line.symbol == "VUSA")

EDGE = 0.012


def _window(bars: Sequence[Bar]) -> Cell:
    return Cell("breakout_20_10", VUSA, bars[0].day, bars[-1].day)


def _judge(bars: Sequence[Bar], count: int = 2) -> Folded:
    return folds.judge(_window(bars), bars, TEN_K, POUND, count)


def _verdict(*gains: str) -> Verdict:
    days = (DAY, DAY)
    made = tuple(
        Priced(Trade(*days), 1, Decimal(1), 1 + Decimal(g), FREE, days, None) for g in gains
    )
    return rung.verdict(Key(Cell("breakout_20_10", VUSA, DAY, DAY), "code", "data"), made)


def _t(verdict: Verdict) -> Decimal:
    assert verdict.t is not None
    return verdict.t


def test_a_window_is_cut_into_equal_parts_and_a_trade_across_a_boundary_is_in_neither() -> None:
    bars = _bars(SHAPE)  #: 25 bars: bought on bar 20's close, sold on bar 23's, filled on bar 24
    days = [bar.day for bar in bars]  #: cut in five parts of five, each beside all before it
    want = [(days[0], days[5 * n - 1], days[5 * n], days[5 * n + 4]) for n in range(1, 5)]
    assert [(i.start, i.end, o.start, o.end) for i, o in folds.cut(_window(bars), bars, 4)] == want
    inner = Cell("breakout_20_10", VUSA, days[2], days[12])  #: its own bars, parts a bar apart
    ends = [(i.end, o.start, o.end) for i, o in folds.cut(inner, bars, 2)]
    assert ends == [(days[4], days[5], days[8]), (days[8], days[9], days[12])]
    for count, bad in [(0, bars), (25, bars), (1, bars[:1])]:
        with pytest.raises(ValueError, match=f"on {VUSA.symbol},.*cannot be cut"):
            folds.cut(_window(bad), bad, count)
    assert len(folds.cut(_window(bars), bars, 24)) == 24, "a bar a part is the limit"
    research = replace(LINES[0], symbol="ABBV")  #: a research line the desk does not trade
    assert research not in LINES
    wide = Cell("breakout_20_10", research, bars[0].day, bars[-1].day)
    assert {c.line for pair in folds.cut(wide, bars, 4) for c in pair} == {research}
    (trade,) = rung.judge(cell.run(_window(bars), bars), bars, TEN_K, POUND).trades
    (last,) = _judge(bars, 1).folds  #: bars 12 to 24 hold the whole trade
    assert last.outside.trades == (trade,) and last.inside.trades == ()
    split = _judge(bars, 7)  #: the last fold begins on bar 21, the trade already bought
    assert [f.outside.key.cell.start for f in split.folds][-2:] == [bars[18].day, bars[21].day]
    assert all(fold.inside.trades == fold.outside.trades == () for fold in split.folds)


def test_an_edge_passes_every_fold_a_dead_one_is_caught_and_each_fold_is_a_luck_trial() -> None:
    for seed in range(3):
        alive, none = _judge(_walk(seed, EDGE, EDGE, EDGE)), _judge(_walk(seed, 0, 0, 0))
        assert alive.passed and all(f.inside.passed and f.outside.passed for f in alive.folds)
        assert all(len(f.outside.trades) >= rung.MIN_TRADES for f in alive.folds), seed
        assert not none.passed and not any(f.outside.passed for f in none.folds), seed
        bars = _walk(seed, EDGE, EDGE, 0)  #: no edge in the last third; the first rung still passes
        assert rung.judge(cell.run(_window(bars), bars), bars, TEN_K, POUND).passed, seed
        died = _judge(bars)
        assert not died.passed and died.worst is died.folds[1], seed
        #: side by side: strong on all it had seen, nothing on what it had not
        assert died.worst.inside.passed and _t(died.worst.inside) > 5 > 1 > _t(died.worst.outside)
        #: nothing after a fold's end is read: its two verdicts are the living edge's own
        assert died.folds[0] == alive.folds[0] and died.worst.inside == alive.folds[1].inside
        gap = _judge(_walk(seed, EDGE, 0, EDGE))  #: one bad fold in the middle fails it
        assert not gap.passed and gap.worst is gap.folds[0] and gap.folds[1].outside.passed
        assert gap.folds[1].inside.passed, "and its in-sample alone would not have said so"
        #: each fold is a luck trial, four here, and the living edge's folds all survive luck
        assert alive.trials == tuple(f.outside for f in alive.folds) and len(alive.trials) == 2
        judged = luck.correct([*alive.trials, *died.trials], 0)
        assert [(j.trials, j.passed) for j in judged] == [(4, True)] * 3 + [(4, False)], seed


def test_the_worst_fold_is_the_fewest_standard_errors_up_and_too_few_trades_is_lowest() -> None:
    good, poor = _verdict("0.03", "0.02", "0.04"), _verdict("0.02", "-0.02", "0.01")
    lost, one = _verdict("-0.03", "-0.01", "-0.04"), _verdict("0.5")
    assert one.t is None and _t(lost) < 0 < _t(poor) < _t(good)
    assert Folded((Fold(lost, good), Fold(good, poor))).worst.outside is poor, "out-of-sample only"
    assert Folded((Fold(good, poor), Fold(good, lost), Fold(good, good))).worst.outside is lost
    assert Folded((Fold(good, lost), Fold(good, one), Fold(good, one))).worst.outside is one
    first, second = Fold(good, poor), Fold(lost, poor)
    assert Folded((first, second)).worst is first, "of two equally bad, the older"
    with pytest.raises(ValueError, match="no folds"):
        Folded(())
    many = _verdict(*["0.08", "-0.02", "0.03"] * 10)  #: a failed fold is worst, whatever its t
    assert many.passed and not good.passed and _t(good) > _t(many) > 3
    thin = Folded((Fold(many, many), Fold(many, good), Fold(many, many)))
    assert thin.worst.outside is good and not thin.passed
    assert Folded((Fold(many, good), Fold(many, poor))).worst.outside is poor
    assert Folded((Fold(lost, many), Fold(one, many))).passed, "every fold passed"
    #: failing fairly: a thin fold is not enough evidence, never a fail; a fold that failed
    #: on enough trades is worse; and a fold with no trades at all is a fault in the test
    failed, empty = _verdict(*["0.01", "-0.02", "0.01"] * 10), _verdict()
    assert (thin.answer, failed.answer, empty.answer) == (Answer.THIN, Answer.FAIL, Answer.FAULT)
    fair = Folded((Fold(many, good), Fold(many, failed), Fold(many, lost)))
    assert fair.worst.outside is failed and fair.answer is Answer.FAIL and _t(lost) < _t(failed)
    faulty = Folded((Fold(many, failed), Fold(many, empty), Fold(empty, many)))
    assert faulty.worst.outside is empty and faulty.answer is Answer.FAULT and not faulty.passed


def test_a_market_that_begins_after_its_window_is_short_by_its_missing_sessions() -> None:
    bars = _bars(SHAPE)[4:7]  #: Tuesday to Thursday, 5 to 7 January 2010
    usd = (Cell("breakout_20_10", AAPL, bars[0].day, bars[-1].day), bars)
    assert folds.gaps([usd, (_window(bars), bars)]) == ()
    holed = (usd[0], bars[::2])  #: Wednesday 6 January missing, a session of US
    (said,) = folds.gaps([holed])
    assert said == f"AAPL has no bar on {bars[1].day}, a session of US"
    folds.preflight([usd])  #: whole: the set starts
    with pytest.raises(folds.Gaps, match=f"^1 gap in the set's inputs.* {bars[1].day}"):
        folds.preflight([holed])
    late = (usd[0], bars[1:])  #: a market whose first bar is a session after its cell's start
    assert folds.gaps([late]) == (f"AAPL has no bar on {bars[0].day}, a session of US",)
    #: 1% FAULT is published; over 1% is not
    assert folds.published(1, 100) and not folds.published(1, 99) and folds.published(0, 0)


def test_each_kind_of_gap_in_a_sets_inputs_is_answered_by_its_rule() -> None:
    """A gap the writer may fill refuses the set; one no source holds leaves its line out, named,
    over the window the pre-flight reads (DECISIONS, 1 Dec, rungs-epon-gaps)."""
    #: AMCR, June 2019: a bar long before its window, none on its first sessions (its listing)
    week = _bars(SHAPE)[3:7]  #: Monday 4 to Thursday 7 January 2010
    todo = [Cell("breakout_20_10", AAPL, week[1].day, week[-1].day)]
    door = {AAPL: [week[0], *week[2:]]}
    with pytest.raises(folds.Gaps, match=f"^1 gap .* {week[1].day}"):  #: unnamed: the writer's
        ladder_preflight.preflight(todo, lambda line: door.get(line, week))
    named = {"AAPL": frozenset({week[1].day})}  #: asked of every source, none holds it
    left = ladder_preflight.holed(todo, lambda line: door.get(line, week), named)
    said = f"1 sessions no source holds (the greenkeeper's), the first {week[1].day}"
    assert left == {todo[0]: f"AAPL (US): left out, {said}"}, "named by line, the same window"


def test_one_lines_missing_rate_faults_that_line_never_the_rules_folds() -> None:
    """O314: one missing pound rate faulted 4,945 cells of six rules; a year counts only the trades
    sold inside it, never one still held at 31 December sold there on paper."""
    walk = _walk(1, EDGE, days=366 * 3)  #: 2010 to 2 January 2013: 2012 the fold
    rates = {bar.day: Decimal("0.8") for bar in walk}
    hole, held = date(2011, 4, 1), date(2012, 3, 10)  #: days AAPL holds: before the year; in it
    pair = [(Cell("breakout_20_10", line, walk[0].day, walk[-1].day), walk) for line in (VUSA, AAPL)]
    whole = folds.pool(pair, TEN_K, rates, 1).worst
    before = folds.pool(pair, TEN_K, {d: r for d, r in rates.items() if d != hole}, 1).worst
    assert before.lines == whole.lines == 2 and before.trades == whole.trades, "the year stands"
    assert before.unrated == (f"AAPL: no rate of pounds per USD on {hole}",) and not whole.unrated
    inside = folds.pool(pair, TEN_K, {d: r for d, r in rates.items() if d != held}, 1)
    assert inside.worst.lines == 1 and inside.worst.unrated == (f"AAPL: no rate of pounds per USD on {held}",)
    assert f"AAPL: no rate of pounds per USD on {held}" in inside.reason
    #: a breakout bought on 29 December 2010, still held at the year's end: no trade of 2010
    late = _bars([10] * 342 + SHAPE)
    late = tuple(replace(b, day=date(2010, 1, 1) + timedelta(n)) for n, b in enumerate(late))
    year = folds.pool([(Cell("breakout_20_10", VUSA, late[0].day, late[-1].day), late)], TEN_K, POUND, 1)
    assert [(y.year, y.trades, y.answer) for y in year.years] == [(2010, 0, Answer.FAULT)]
