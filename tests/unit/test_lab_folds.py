"""The ladder's folds rung: each fold judged beside the history before it, verdict on the worst."""

from __future__ import annotations

import tracemalloc
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from test_lab_luck import DAY
from test_lab_rung import AAPL, FREE, POUND, SHAPE, TEN_K, _bars, _walk

from desk.lines import LINES
from desk.store import Bar
from lab import cell, folds, ladder_preflight, rung
from lab.cell import Cell, Key, Trade
from lab.folds import Fold, Folded
from lab.rung import Answer, Priced, Verdict

VUSA = next(line for line in LINES if line.symbol == "VUSA")

EDGE = 0.012
CEILING = 2_200_000  #: bytes: a rule's pool, whatever its line count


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


def test_an_edge_passes_every_fold_and_a_dead_one_is_caught() -> None:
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


def test_a_folded_window_hands_the_luck_rung_no_trials() -> None:
    folded = _judge(_walk(0, EDGE, EDGE, EDGE))  #: a fold is never a trial: nothing is picked
    assert folded.passed and not hasattr(folded, "trials"), "the luck rung is handed none"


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
    #: failing fairly: a thin fold is not enough evidence, never a fail, and so is a fold with
    #: no trade at all (his 11 Dec); a fold that failed on enough trades is worse than either
    failed, empty = _verdict(*["0.01", "-0.02", "0.01"] * 10), _verdict()
    assert (thin.answer, failed.answer, empty.answer) == (Answer.THIN, Answer.FAIL, Answer.THIN)
    fair = Folded((Fold(many, good), Fold(many, failed), Fold(many, lost)))
    assert fair.worst.outside is failed and fair.answer is Answer.FAIL and _t(lost) < _t(failed)
    quiet = Folded((Fold(many, many), Fold(many, empty), Fold(empty, good)))
    assert quiet.worst.outside is empty and quiet.answer is Answer.THIN and not quiet.passed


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
    assert folds.published(1, 100) and not folds.published(1, 99) and not folds.published(0, 0)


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
    said = f"1 session no source holds (the greenkeeper's), the first {week[1].day}"
    assert left == {todo[0]: f"AAPL (US): left out, {said}"}, "named by line, the same window"


def test_one_lines_missing_rate_faults_that_line_never_the_rules_folds() -> None:
    """O314: one missing pound rate (2007-04-19) raised through six rules' folds, 4,945 cells."""
    walk = _walk(1, EDGE, days=366 * 3)  #: 2010 to 2 January 2013: 2011 and 2012 the folds
    rates = {bar.day: Decimal("0.8") for bar in walk}
    gap = date(2011, 4, 1)  #: a day AAPL holds a trade, in the first fold
    usd = (Cell("breakout_20_10", AAPL, walk[0].day, walk[-1].day), walk)
    holed = {d: r for d, r in rates.items() if d != gap}
    alone = folds.pool([(_window(walk), walk)], TEN_K, rates, 2)
    one = folds.pool([(_window(walk), walk), usd], TEN_K, holed, 2)
    said = f"AAPL: no rate of pounds per USD to price {gap} by: None"
    left = f"1 left out for want of a rate, first {said}"
    assert one.years == alone.years and one.unrated == (said,) and left in one.reason
    assert folds.pool([(_window(walk), walk), usd], TEN_K, rates, 2).unrated == ()
    with pytest.raises(ValueError, match=f"^no line of the rule can be priced: {said}$"):
        folds.pool([usd], TEN_K, holed, 2)
    young = walk[400:]  #: from 2011: its years too few once AAPL is left out, and AAPL named
    with pytest.raises(ValueError, match=f"no 2 whole years of history to fold; {left}$"):
        folds.pool([(_window(young), young), usd], TEN_K, holed, 2)


def test_a_day_with_no_pound_rate_is_found_only_by_the_folds_rung() -> None:
    """One home (pattern 8): the pre-flight asks the folds rung which line's window has a day
    no pound rate prices; a missing day outside the window names nothing."""
    walk = _walk(1, EDGE, days=40)
    gap, c = walk[20].day, Cell("breakout_20_10", AAPL, walk[10].day, walk[-1].day)
    rates = {bar.day: Decimal("0.8") for bar in walk if bar.day != gap}
    said = f"AAPL: no rate of pounds per USD to price {gap} by: None"
    assert folds.unrated(c, ((VUSA, walk), (AAPL, walk)), rates) == said
    assert folds.unrated(replace(c, start=walk[21].day), ((AAPL, walk),), rates) is None
    assert not hasattr(ladder_preflight, "_unrated")


def test_a_rules_pool_peaks_the_same_with_six_lines_as_with_two() -> None:
    """O360: clenow_momentum's 1,079 lines, each marked a Decimal a day at once, held 16.9 GB;
    each line's marks are summed into its years and let go before the next is judged. A line
    pooled twice over is marked once (O410: 15 markings of one line, 279.6 s loaded)."""
    walk = _walk(2, EDGE, days=1500)  #: 2010 to 8 February 2014: 2011 to 2013 the folds
    one = (_window(walk), walk)
    folds.pool([one], TEN_K, POUND, 3)  #: caches filled
    peaks, pooled = [], []
    for count in (2, 6):
        tracemalloc.start()
        pooled.append(folds.pool([one] * count, TEN_K, POUND, 3))
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    assert peaks[1] < CEILING and peaks[1] < peaks[0] * 1.1, peaks
    two, six = (p.years for p in pooled)
    pinned = [(2011, 6, 30, "2.178495", "4.789796", Answer.PASS)]  #: the frame's own figures
    pinned += [(2012, 6, 18, "3.852915", "5.078729", Answer.THIN)]  #: 3 trades a line a year
    pinned += [(2013, 6, 18, "4.195445", "6.361133", Answer.THIN)]
    got = [(y.year, y.lines, y.trades, f"{y.t:.6f}", f"{y.before:.6f}", y.answer) for y in six]
    assert got == pinned and {y.answer for y in two} == {Answer.THIN}


def test_a_rule_that_trades_on_no_line_of_its_pool_is_a_fault_on_every_cell() -> None:
    """His ruling, 11 Dec ("Yes, unless never trades"): a line with no trade is THIN at the first
    rung, but a rule that trades on no line of its set (its code broken, its entry never met) is
    the folds rung's FAULT, a HARD rung, so the set's FAULT share still withholds its table."""
    flat, walk = _bars([10] * 800), _walk(1, EDGE, days=800)  #: 2010 and 2011 the folds
    dead = folds.pool([(_window(flat), flat)], TEN_K, POUND, 2)
    assert (dead.traded, dead.answer) == (0, Answer.FAULT), "no line traded: the rule's fault"
    assert dead.reason == "no judged trade on any line of the rule over its window"
    alive = folds.pool([(_window(flat), flat), (_window(walk), walk)], TEN_K, POUND, 2)
    assert alive.traded > 0 and alive.answer is not Answer.FAULT, alive.reason
    assert Answer.FAULT not in {y.answer for y in alive.years}


def test_a_pass_with_no_judged_cell_or_only_errors_is_never_published() -> None:
    """An errored cell is a FAULT cell, and a set with no judged cell is withheld, in words."""
    from lab import ladder_parts

    ok, broke = {"rungs": {"first": ["WEAK", ""]}}, {"error": "no bars", "tried": "t"}
    assert ladder_parts.faults([]) == (["NOT PUBLISHED: 0 of 0 cells FAULT, 0 judged"], False)
    said, shown = ladder_parts.faults([broke] * 3)
    assert not shown and said[0] == "FAULT: 3 of 3 cells ended in error: no bars"
    said, shown = ladder_parts.faults([ok] * 98 + [broke])
    assert not shown and said[-1] == "NOT PUBLISHED: 1 of 99 cells FAULT, 98 judged"
    assert ladder_parts.faults([ok] * 99 + [broke])[1]
    unrated = {"error": "ValueError: a gap in the pound's rates, to be filled from DEXUSUK: x"}
    assert ladder_parts.faults([ok] * 99 + [unrated])[1]  #: not judged, never a FAULT
