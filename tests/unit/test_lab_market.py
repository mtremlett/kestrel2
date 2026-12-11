"""The market's rung: the edge judged against the market risk it took; a rule that only rides
its market fails, and a planted edge of its own passes."""

from __future__ import annotations

import ast
import math
import random
import tomllib
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_ladder import CALIBRATED_COSTS, EDGE, ISF, NOISE, _door, _set, rated
from test_lab_rung import AAPL, POUND, SHAPE, _bars, _judge, _walk

from desk import lines, orders_parts
from desk.lines import LINES, YARDSTICK
from desk.orders import Settings
from desk.store import Bar
from lab import cell, folds, ladder_preflight, market, rung
from lab.cell import Cell
from lab.rung import Answer

ROOM = Settings(Decimal(100_000))  #: room for a share of a market that has risen a hundredfold
IDTL = next(line for line in LINES if line.symbol == "IDTL")
VUSA = _judge(_bars(SHAPE), 24).key.cell.line
NOT_PASSED = (Answer.DOUBT, Answer.FAIL)  #: a t near nothing is in DOUBT, far below it FAIL


def _rising(seed: int, days: int = 5000) -> tuple[Bar, ...]:
    """A market that climbs whatever came before: nothing to time. Its rider must still earn
    after costs, so the climb is 0.09% a day and a twentieth of a trip's spread and slippage
    at the desk's own rates (read now, never copied): a tenth of 1% at 0.05% a side."""
    rng, closes = random.Random(seed), [10.0]  # noqa: S311 - a repeatable test walk, not a secret
    trip = float(2 * orders_parts.HALF_SPREAD + 2 * orders_parts.SLIPPAGE)
    while len(closes) < days:
        closes.append(closes[-1] * (1.0009 + trip / 20 + rng.gauss(0, 0.01)))
    return _bars(closes)


def _against(bars: tuple[Bar, ...], held: tuple[Bar, ...], end: int = -1) -> market.Against:
    return market.judge(_judge(bars, end, room=ROOM), bars, YARDSTICK, held, POUND)


def _t(found: market.Against) -> tuple[float, float]:
    assert found.line is not None and found.wide is not None
    return found.line.t, found.wide.t


def test_a_rule_that_only_rides_its_market_fails_and_an_edge_of_its_own_passes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for seed in (1, 2, 4, 5):  #: four markets whose rider the first rung passes
        up = _rising(seed + 100)  #: its own draws: the walks share none with it
        rider = _against(up, up)  #: the breakout on the rising market itself
        assert rider.verdict.passed, "it earned, after costs: the first rung passes it"
        assert max(_t(rider)) < 1 and rider.answer in NOT_PASSED, (seed, _t(rider))
        assert rider.wide is not None and 0.3 < rider.wide.beta < 0.9, "in it half its days"
        #: a line that climbs of itself beside a flat market: its rider beats the market by
        #: the line's own climb, and has still found nothing
        alone = _against(up, _walk(seed, 0))
        assert alone.verdict.passed and alone.answer in NOT_PASSED, seed
        assert _t(alone)[0] < 1 and _t(alone)[1] > 2.5, (seed, _t(alone))
        #: a planted edge is its own: in for the line's rises and out for the rest
        edge = _against(_walk(seed, 0.008), up)
        assert edge.answer is Answer.PASS and min(_t(edge)) > 2.5, (seed, _t(edge))
        assert edge.wide is not None and abs(edge.wide.beta) < 0.05 and 4900 < edge.days <= 4999
        none = _against(_walk(seed, 0), up)
        assert none.answer in NOT_PASSED and max(_t(none)) < 1, (seed, _t(none))
        #: too few trades are not enough evidence here either, and nothing is measured
        few = _against(_walk(seed, 0)[:1500], up)
        assert (few.answer, few.line, few.wide, few.days) == (Answer.THIN, None, None, 0)
    #: the bar sits between these two, and the lesser of the two excesses is the one judged;
    #: their t's, a hair either side of 2, were worked at CALIBRATED_COSTS: judged at them
    rated(monkeypatch, CALIBRATED_COSTS)
    faint, just = (
        _against(_walk(24, 0.0035), _rising(100)),
        _against(_walk(27, 0.004), _rising(100)),
    )
    assert _t(faint)[0] > 2.1 and 1.97 < _t(faint)[1] < 2 and faint.answer is Answer.DOUBT
    assert 2 < min(_t(just)) < max(_t(just)) < 2.05 and just.answer is Answer.PASS
    none = _against(_bars(SHAPE), _rising(0), 20)  #: bought on the last close, never filled
    assert none.answer is Answer.THIN, "no trade on the line: not enough evidence (his 11 Dec)"


def test_a_market_one_session_short_is_refused_by_the_preflight_never_faulted_in_the_cell() -> None:
    (todo,) = _set(VUSA)  #: the line read to its last bar in the window, and its market with it
    last = market.reach(EDGE, todo.start, todo.end)
    short = _door({VUSA: EDGE, ISF: [bar for bar in NOISE if bar.day != last]})
    ladder_preflight.preflight([todo], _door({VUSA: EDGE, ISF: NOISE}))  #: as long: it starts
    with pytest.raises(folds.Gaps, match=f"ISF has no bar on {last}, a session of LSE"):
        ladder_preflight.preflight([todo], short)  #: one session short: refused, by name


def test_a_trade_not_judged_ends_the_days_counted_on_the_day_it_was_bought() -> None:
    bars, up = _walk(0, 0.008), _rising(100)

    def trades(n: int, start: int = 0) -> tuple[cell.Trade, ...]:
        return cell.run(Cell("breakout_20_10", VUSA, bars[start].day, bars[n].day), bars).trades

    #: bought on the window's last close, its buy never fills: the one trade not judged
    end = next(n for n in range(4000, 5000) if trades(n)[-1].bought == bars[n].day)
    cut = _against(bars, up, end)
    assert cut.verdict.trades[-1].trade == trades(end)[-2], "the last trade is not judged"
    assert bars[cut.days].day == trades(end)[-1].bought, "bar 0 moves from nothing"
    #: still held at the window's end, it is judged, marked at its last close (his 29 Nov)
    ends = ((n, trades(n)[-1]) for n in range(4000, 5000))
    held = next(n for n, t in ends if t.sold is None and t.bought < bars[n].day)
    assert _against(bars, up, held).verdict.trades[-1].trade == trades(held)[-1]
    #: the days before a window's start warm the rule, and are not counted
    late = cell.run(Cell("breakout_20_10", VUSA, bars[1000].day, bars[end].day), bars)
    after = market.judge(rung.judge(late, bars, ROOM, POUND), bars, YARDSTICK, up, POUND)
    assert after.answer is Answer.PASS and cut.days - after.days == 999


def test_a_cell_starting_on_its_markets_first_bar_is_judged_from_its_second_day() -> None:
    bars, up = _walk(0, 0.008), _rising(100)  #: the market's first bar is the cell's start
    run = cell.run(Cell("breakout_20_10", VUSA, bars[1000].day, bars[-1].day), bars)
    young = up[1000:]
    whole = rung.judge(run, bars, ROOM, POUND)
    first = market.judge(whole, bars, YARDSTICK, young, POUND)
    assert first.answer is Answer.PASS, first.fault  #: no FAULT for the day before its market
    assert market.judge(whole, bars, YARDSTICK, up, POUND).days - first.days == 1
    later = market.judge(whole, bars, YARDSTICK, young[:5] + young[6:], POUND)
    assert f"VUAG has no bar on {young[5].day}" in later.fault, "a later hole is still a fault"
    late = market.judge(whole, bars, YARDSTICK, young[1:], POUND)
    assert f"VUAG has no bar on {young[0].day}" in late.fault, "a market starting late is short"


def test_each_day_of_a_trade_is_marked_at_its_close_and_the_days_sum_to_its_gain() -> None:
    bars = _bars(SHAPE)
    gbp = _judge(bars, 24).trades  #: 192 shares bought at 10.70 on bar 21, stopped on bar 23
    days = market.daily(gbp, bars, VUSA, POUND)
    paid = Decimal("2054.4")
    assert days == {
        bars[21].day: (192 * Decimal(11) - paid) / paid,
        bars[22].day: Decimal(0),
        bars[23].day: (Decimal("1797.12") - gbp[0].costs.total - 192 * Decimal(11)) / paid,
    }
    assert abs(sum(days.values()) - gbp[0].gain) < Decimal("1e-25")
    #: a dollar line is marked at each day's own rate, so the currency's move is in its days
    fills = {bars[21].day: Decimal("0.8"), bars[23].day: Decimal("0.75")}
    usd = _judge(bars, 24, "AAPL", fills).trades
    with pytest.raises(ValueError, match=f"no rate of pounds per USD to price {bars[22].day}"):
        market.daily(usd, bars, AAPL, fills)
    marked = market.daily(usd, bars, AAPL, fills | {bars[22].day: Decimal("0.7")})
    assert marked[bars[22].day] == 240 * 11 * Decimal("-0.1") / paid, "the dollar fell a tenth"
    assert abs(sum(marked.values()) - usd[0].gain) < Decimal("1e-25")
    #: bought and stopped on one day: the whole gain is that day's
    (once,) = market.daily([replace(gbp[0], held=(bars[21].day,) * 2)], bars, VUSA, POUND).values()
    assert once == gbp[0].gain


def test_the_fit_is_the_least_squares_line_and_its_excess_is_judged_in_standard_errors() -> None:
    moves = [1.0, -1.0, 2.0, -2.0]  #: they sum to nothing, as does the noise, set square to them
    own = [2 * m + 0.5 + e for m, e in zip(moves, (0.25, 0.25, -0.25, -0.25), strict=True)]
    fit = market.fit(own, moves)
    assert (fit.beta, fit.excess) == (2.0, 0.5)
    assert math.isclose(fit.t, 0.5 / math.sqrt(0.125 / 4)), "0.25 squared, four times, over two"
    #: a market that is not flat on average takes its share of the doubt about the excess
    lifted = market.fit(own, [m + 1 for m in moves])
    assert (lifted.beta, lifted.excess) == (2.0, -1.5)
    assert math.isclose(lifted.t, -1.5 / math.sqrt(0.125 * (1 / 4 + 1 / 10)))
    with pytest.raises(ValueError, match="never moved"):
        market.fit(own, [1.0] * 4)
    with pytest.raises(ValueError, match="no spread"):
        market.fit([2 * m for m in moves], moves)


def test_what_cannot_be_the_market_it_took_is_refused() -> None:
    bars, up = _walk(0, 0.008), _rising(100)
    verdict = _judge(bars, -1)
    with pytest.raises(ValueError, match="AAPL trades on US, VUSA on LSE"):
        market.judge(verdict, bars, AAPL, up, POUND)
    hole = bars[2500].day
    #: a counted day with no bar is a named data fault, not a crash
    lost = market.judge(verdict, bars, YARDSTICK, up[:2500] + up[2501:], POUND)
    assert lost.answer is Answer.FAULT and (lost.line, lost.wide, lost.days) == (None, None, 0)
    assert f"VUAG has no bar on {hole} to set beside it" in lost.fault
    #: L20: before a set starts, its input is read against the one calendar
    gap, span = up[:2502] + up[2503:], (up[0].day, up[-1].day)
    assert market.gaps(YARDSTICK, up, *span) == ()
    said = f"VUAG has no bar on {up[2502].day}, a session of LSE"
    assert market.gaps(YARDSTICK, gap, *span) == (said,)
    shut = replace(YARDSTICK, suspended=frozenset({up[2502].day}))  #: a suspension is no gap
    assert market.gaps(shut, gap, *span) == ()
    with pytest.raises(ValueError, match="did not make the verdict"):
        market.judge(verdict, bars[:-1], YARDSTICK, up, POUND)
    with pytest.raises(ValueError, match="never moved"):
        market.judge(verdict, bars, YARDSTICK, _bars([10] * 5000), POUND)
    #: a dollar market is read in pounds at each day's own rate, whatever the line's currency
    with pytest.raises(ValueError, match=f"IDTL: no rate of pounds per USD to price {bars[0].day}"):
        market.judge(verdict, bars, IDTL, up, POUND)


def test_a_symbol_out_of_lines_is_found_among_the_reference_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy = next(line for line in lines.REFERENCE if line.symbol == "SPY")
    assert market.line_for("IDTL") == IDTL and market.line_for("SPY") == spy
    monkeypatch.setattr(lines, "LINES", tuple(x for x in LINES if x not in lines.REFERENCE))
    assert market.line_for("SPY") == spy  #: SPY out of LINES is still the market, read as reference
    with pytest.raises(ValueError, match="NOPE: in neither"):
        market.line_for("NOPE")


def test_the_books_concentration_is_read_by_a_verdict_or_not_kept() -> None:
    """The book's concentration (its independent bets) counts against the lab's ceiling only
    if another lab module reads it: unread, it is dead code (canon A1.3), kept in git alone."""
    lab = Path(market.__file__).parent
    read = {
        alias.name if node.module == "lab" else node.module
        for p in lab.glob("*.py")
        if p.stem != "bets"
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.module
        for alias in node.names
    }
    assert not (lab / "bets.py").exists() or {"bets", "lab.bets"} & read


def test_no_rungs_module_says_nothing_calls_it_while_one_does() -> None:
    """A rungs module whose docstring says nothing calls it is imported by no lab/ or desk/
    module: the market rung said so while every verdict judged by it (pattern 18)."""
    root = Path(market.__file__).parents[1]
    lane = tomllib.loads((root / "manifest" / "rungs.toml").read_text(encoding="utf-8"))
    idle = {
        name[:-3].replace("/", ".")
        for name in lane["modules"]
        if "nothing calls"
        in " ".join(
            (ast.get_docstring(ast.parse((root / name).read_text(encoding="utf-8"))) or "").split()
        )
    }
    called = {
        f"{node.module}.{alias.name}" if node.module == "lab" else node.module
        for p in [*root.glob("lab/*.py"), *root.glob("desk/*.py")]
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module
        and f"{p.parent.name}.{p.stem}" not in idle
        for alias in node.names
    }
    assert not idle & called
