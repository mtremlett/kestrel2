"""The basket: a rule's lines pooled as one portfolio, judged on the pooled after-cost gains, and
its retail rung beside the market, on known answers worked by hand (R-RUNNER-229)."""

from __future__ import annotations

import json
import random
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import linear_regression
from typing import Any

import numpy as np
import pytest
from test_lab_ladder import (  # noqa: F401 - used by name
    EDGE,
    ISF,
    VUSA,
    _door,
    _rows,
    _set,
    shares_once,
)
from test_lab_rung import FREE, POUND, _bars

from desk import venues
from desk.command import CAPITAL
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import HOLDINGS, Charges, Leg
from desk.store import Bar
from lab import basket, book_fall, folds, ladder, ladder_table, rung, rung_ci, verdict, weather
from lab.basket import Against, Standing, standing
from lab.cell import Cell, Key, Trade
from lab.market import fit
from lab.rung import Answer, Priced, Verdict

DAY = date(2010, 1, 1)
MONDAY = date(2010, 1, 4)
LINE_NAMES = ("VUSA", "ISF", "SMGB")


#: 12 gains alternating 5% and 1%: pooled, a yearly Sharpe of 2.81, over the one rule's stop
SHARP = (Decimal("0.05"), Decimal("0.01")) * 6
#: 12 gains alternating 5% and -1%: pooled, a yearly Sharpe of 1.25 and a deflated one of 0.95
CALM = (Decimal("0.05"), Decimal("-0.01")) * 6
RULE = "breakout_20_10"
NL = chr(10)
UNRUN = basket.LadderRungs(())  #: the ladder handed no rung


def _line_verdict(symbol: str, gains: tuple[Decimal, ...] = SHARP) -> Verdict:
    """12 trades of a line: `gains` after a pound's commission (the costs rung reads costs)."""
    pound = replace(FREE, commission=Decimal(1))
    priced = tuple(
        Priced(Trade(DAY, DAY), 1, Decimal(100), 101 + 100 * g, pound, (DAY, DAY), None)
        for g in gains
    )
    line = next(one for one in LINES if one.symbol == symbol)
    window = Cell("breakout_20_10", line, DAY, DAY + timedelta(days=3652))
    return rung.verdict(Key(window, "code", symbol), priced)


def test_three_thin_lines_make_one_basket_of_36_trades_judged_on_the_pooled_gains(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(verdict, "EASED", True)
    lines = [_line_verdict(s) for s in LINE_NAMES]
    assert {v.answer for v in lines} == {Answer.THIN}  #: none is judged alone: 12 of 30
    row = basket.row(7, RULE, lines, 50, Answer.PASS, None, UNRUN)
    #: by hand: 36 gains, 18 of 0.05 and 18 of 0.01; mean 0.03, each 0.02 from it, so the
    #: sample variance is 36 * 0.0004 / 35, the standard error sqrt(0.0004 / 35), and
    #: t = 0.03 / sqrt(0.0004 / 35) = 0.03 * sqrt(87500) = 8.874: above 2 on 36 trades, PASS
    assert row["trades"] == 36
    #: the first rung passes; the pooled yearly Sharpe of 2.81 is the one rule's hard stop
    assert row["rungs"]["first"][0] == "PASS" and row["answer"] == "STOP"
    assert row["cell"] == ["breakout_20_10", *basket.NAME, "2010-01-01", "2020-01-01"]
    assert row["trials"] == 50
    assert "36 trades judged" in row["rungs"]["first"][1]
    assert "8.87 standard errors" in row["rungs"]["first"][1]
    #: handed no market and no survival: its luck, years, market and survival are FAULTs
    assert {n: row["rungs"][n][0] for n in basket.asked()} == {
        "costs": "PASS",
        "luck": "FAULT",
        "years": "FAULT",
        "market": "FAULT",
        "survival": "FAULT",
    }
    assert not verdict.goes(row)
    stale = Against(LINES[0], (), {}, {})  #: a market holding no bars: the retail rung FAULTs
    sour = basket.row(7, RULE, lines, 50, Answer.PASS, stale, UNRUN)
    assert sour["rungs"]["retail"][0] == sour["rungs"]["market"][0] == "FAULT"  #: never a PASS
    assert sour["answer"] == "STOP"  #: the yearly stop is said as it was


def test_a_baskets_row_is_never_made_without_the_rungs_the_ladder_ran() -> None:
    """A row made with no word of the ladder's rungs is refused, never every rung quietly unrun."""
    with pytest.raises(TypeError, match="ran"):
        lines = [_line_verdict(s) for s in LINE_NAMES]
        basket.row(7, RULE, lines, 50, Answer.PASS, None)  # type: ignore[call-arg]


def test_a_rule_passes_on_its_five_checks_and_no_other_rung_holds_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """His 12 Dec: costs, luck, years, the market and survival (the lesser of the stress and the
    resampled book) are the answer. A failed sixth rung changes none; a pool that only rides its
    market FAILs; luck short of its bar but over the paper trial's is INCUBATE; the row names the
    size its book passed at."""
    monkeypatch.setattr(verdict, "EASED", True)
    calm = [_line_verdict(s, CALM) for s in LINE_NAMES]
    held, rates = Against(LINES[0], (), {}, {}), {DAY: Decimal(1)}

    def answer(
        market: Answer = Answer.PASS,
        luck: Answer = Answer.PASS,
        carlo: Answer = Answer.PASS,
        stress: Answer = Answer.PASS,
    ) -> dict[str, Any]:
        monkeypatch.setattr(basket, "_marked_days", lambda *_: ((luck, ""), (Answer.PASS, "")))
        monkeypatch.setattr(
            basket,
            "grade",
            lambda _b, _a, _n, read: (market if read is basket.beaten else carlo, ""),
        )
        monkeypatch.setattr(book_fall, "judge_book", lambda *_: (carlo, "books of 5 places"))
        on_day = tuple(replace(b, day=DAY) for b in _bars([100]))
        pooled = [(one, on_day) for one in calm]
        survived = basket.survival(pooled, rates, [DAY], RULE, (stress, ""))
        ran = basket.LadderRungs((("shuffle", (Answer.FAIL, "")),))
        return basket.row(7, RULE, calm, 50, stress, held, ran, survived)

    won = answer()
    assert (won["answer"], won["every"], verdict.goes(won)) == ("PASS", True, True)
    assert "books of 5 places" in won["rungs"]["survival"][1]
    assert won["rungs"]["shuffle"][0] == "FAIL"  #: shown, never a hold-back
    assert answer(market=Answer.FAIL)["answer"] == "FAIL"  #: it only rides its market
    assert answer(carlo=Answer.FAIL)["answer"] == answer(stress=Answer.FAIL)["answer"] == "FAIL"
    passes = basket.LadderRungs(tuple((name, (Answer.PASS, "handed")) for name in basket.asked()))
    unmarked = basket.row(7, RULE, calm, 50, Answer.PASS, None, passes)["rungs"]
    #: the ladder never answers one of the five for the basket
    assert (unmarked["market"][0], unmarked["survival"][0]) == ("FAULT", "FAULT")
    assert all(said[1] != "handed" for said in unmarked.values())
    with pytest.raises(ValueError, match="stands on"):  #: no survival is better than its stress
        basket.row(7, RULE, calm, 50, Answer.FAIL, held, UNRUN, (Answer.PASS, ""))
    doubted = answer(luck=Answer.DOUBT)
    assert doubted["answer"] == "INCUBATE" and not verdict.goes(doubted)
    table = verdict.write_table(tmp_path, "T", "Q?", [doubted], ["breakout_20_10"], 3, (1, 2))
    assert "## INCUBATE: paper only" in table.read_text(encoding="utf-8")


def _week(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any, Any, Any, Any]:
    """A five-session week of flat bars, its Wednesday-less copy, a verdict maker, the book
    the survival judge was handed, and the sessions."""
    bars = tuple(replace(b, day=MONDAY + timedelta(i)) for i, b in enumerate(_bars([100] * 5)))
    shut = bars[:2] + bars[3:]  #: no Wednesday
    shares = int(CAPITAL / 100)

    def lined(buy: int, sale: int, own: tuple[Bar, ...]) -> tuple[Verdict, tuple[Bar, ...]]:
        a, b = bars[buy].day, bars[sale].day
        costs = _leg(Leg.BUY, shares, 100) + _leg(Leg.SALE, shares, 100)
        p = Priced(
            Trade(a, b), shares, Decimal(100 * shares), Decimal(100 * shares), costs, (a, b), None
        )
        key = Key(Cell("breakout_20_10", YARDSTICK, a, b), "code", "x")
        return Verdict(key, "b", (p,), Decimal(3), Answer.PASS, ()), own

    seen: list[tuple[Any, int]] = []

    def book(held: Any, length: int, _: str) -> tuple[Answer, str]:
        seen.append((held, length))
        return Answer.PASS, ""

    monkeypatch.setattr(book_fall, "judge_book", book)
    return bars, shut, lined, seen, [b.day for b in bars]


def test_a_trade_is_set_on_every_session_of_the_market_it_held(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One line shut on a Wednesday its market trades: its trade's days stay on their own
    sessions, the shut one a day of nothing, never shifted early."""
    bars, shut, lined, seen, sessions = _week(monkeypatch)
    basket.survival(
        [lined(0, 4, bars), lined(1, 3, shut)], POUND, sessions, "rule", (Answer.PASS, "")
    )
    ((held, length),) = seen
    assert length == 5 and [(t.start, len(t.days)) for t in held] == [(0, 5), (1, 3)]
    assert held[1].days[1] == 0.0  #: Wednesday, its line shut


def test_a_loss_sold_on_a_day_the_market_is_shut_is_in_the_survival_book(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A sale on a day the market is shut is booked to its next session, never lost."""
    bars, _, lined, seen, sessions = _week(monkeypatch)
    nights = sessions[:4] + [sessions[4] + timedelta(3)]
    basket.survival([lined(0, 4, bars)], POUND, nights, "r", (Answer.PASS, ""))
    ((held, length),) = seen
    assert length == 5 and len(held[0].days) == 5


def test_the_retail_rung_stands_in_a_basket_row_only_while_eased_and_given_a_market(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bars = _bars([100] * 40 + [110])
    against = basket.Against(YARDSTICK, bars, POUND, {})
    lines = [replace(_line_verdict(s), trades=()) for s in LINE_NAMES[:1]]
    monkeypatch.setattr(verdict, "EASED", False)
    assert "retail" not in basket.row(7, RULE, lines, 50, Answer.PASS, against, UNRUN)["rungs"]
    monkeypatch.setattr(verdict, "EASED", True)
    assert "retail" not in basket.row(7, RULE, lines, 50, Answer.PASS, None, UNRUN)["rungs"]
    row = basket.row(7, RULE, lines, 50, Answer.PASS, against, UNRUN)
    #: no trade to set beside the market: the first rung's THIN inherited, said WEAK (his 11 Dec);
    #: a rule that trades on no line is FAULT by the folds the set hands its basket
    assert row["rungs"]["retail"][0] == "WEAK"


def test_a_basket_is_handed_every_rung_its_pooled_trades_can_answer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """O215, O314: the unit his ruling judges reads off its pooled trades every rung declared on
    the trades alone (no `redrawn`: costs, cpcv) and is handed the rule's folds, pooled over the
    same lines, and its lines' least stress; only rungs that read one line's bars stay unrun."""
    monkeypatch.setattr(verdict, "EASED", True)
    door, done = _door({VUSA: EDGE, ISF: EDGE}), _set(VUSA, ISF)
    ladder.run(tmp_path, door, {}, done)
    lines = _rows(tmp_path)
    ladder_table.publish(tmp_path, door, {}, (done, [RULE], ()), "n", ladder.FIRST, 2)
    (mine,) = json.loads((tmp_path / "ladder" / "sets" / "1.json").read_text("utf-8"))["rules"]
    pooled = mine["cells"][-1]
    read = {
        "first",
        "luck",
        "deflated",
        "yearly",
        "costs",
        "cpcv",
        "folds",
        "stress",
        "retail",
        "market",
        *basket.asked(),
    }
    assert read <= set(pooled["rungs"]) and pooled["unrun"] == {}
    own, said = lines[0]["rungs"]["folds"], pooled["rungs"]["folds"]  #: the book's marks
    assert said[0] == own[0] and said[1].split(", their mean")[0] == own[1].split(", their mean")[0]
    spy, vuag = (next(one for one in LINES if one.symbol == s) for s in ("SPY", "VUAG"))
    door = _door({spy: EDGE, vuag: EDGE[2000:]})  #: VUAG younger: SPY stands in, pooled once
    rates = {bar.day: Decimal("0.8") for bar in EDGE}
    once, twice = (
        ladder_table.baskets(door, rates, _set(*on), [RULE], ladder.FIRST)[0]
        for on in ((spy,), (spy, vuag))
    )
    assert twice["trades"] == once["trades"] and twice["rungs"] == once["rungs"]


def test_a_rule_whose_lines_are_all_judged_gets_its_basket_row_though_the_set_is_cut_short(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """O314: EPON, ended after 20 of ~30 rules, judged no basket; a set cut short still writes
    the table of each rule whose lines are all judged, its basket charged a look for each rule
    not yet judged (B6), the rest named; a rule with no cell is never the whole of a cut set."""
    monkeypatch.setattr(verdict, "EASED", True)
    door, done = _door({VUSA: EDGE, ISF: EDGE}), _set(VUSA, ISF)
    ladder.run(tmp_path, door, {}, done)
    cut = [*done, *(replace(c, strategy="trend_50_200") for c in done)]
    rules = [RULE, "trend_50_200"]
    said = ladder_table.publish(tmp_path, door, {}, (cut, rules, ()), "n", ladder.FIRST, 2)
    short = "CUT SHORT: 1 of 2 rules judged whole, trend_50_200 not yet"
    assert short + NL + "SET 1: 1 rules" in said
    sets = tmp_path / "ladder" / "sets"
    assert f"## {short}" in (sets / "1.md").read_text("utf-8")
    (mine,) = json.loads((sets / "1.json").read_text("utf-8"))["rules"]
    pooled = mine["cells"][-1]
    assert mine["rule"] == RULE and (pooled["cell"][1], pooled["trials"]) == ("BASKET", 2)
    none = (cut[2:], ["trend_50_200", "no_cell"], ())
    assert ladder_table.publish(tmp_path, door, {}, none, "n", ladder.FIRST, 2) == "n"


@pytest.fixture
def eased_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """The off assertions of these tests: the ladder's easing switch is set off, not assumed."""
    monkeypatch.setattr(verdict, "EASED", False)


#: Market [+10%, -20%, +10%]: 1.1, 0.88, 0.968 -> -3.2%, fell 0.2 from 1.1, mean 0 so Sharpe 0.
MARKET = [0.10, -0.20, 0.10]
#: Basket [+5%, -10%, +4%]: 1.05, 0.945, 0.9828 -> -1.72%, fell 0.1 from 1.05, mean < 0.
HALF_FALL = [0.05, -0.10, 0.04]
#: Market [+5%, +5%, -10%, +5%, +5%]: 1.05^4 * 0.9 -> 9.3956%, fell 0.1, Sharpe 0.02/0.067082.
RISING = [0.05, 0.05, -0.10, 0.05, 0.05]
#: Basket [+10%, -10%, +10%, 0, 0]: 1.089 -> 8.9%, the same fall 0.1, Sharpe 0.02/0.083666.
WHOLE_FALL = [0.10, -0.10, 0.10, 0.0, 0.0]


def test_standing_is_worked_by_hand() -> None:
    got = standing(MARKET)
    assert got.made == pytest.approx(-0.032) and got.fall == pytest.approx(0.2)
    assert got.sharpe == pytest.approx(0.0)
    assert standing(RISING).sharpe == pytest.approx(0.298142, abs=1e-6)
    assert standing(WHOLE_FALL).sharpe == pytest.approx(0.239046, abs=1e-6)


def test_a_basket_that_loses_a_little_but_falls_half_as_far_passes_on_risk() -> None:
    ours, theirs = standing(HALF_FALL), standing(MARKET)
    assert ours.made == pytest.approx(-0.0172) and ours.fall == pytest.approx(0.1)
    assert ours.sharpe < theirs.sharpe  #: the Sharpe clause fails: only the risk clause passes it
    assert -0.0172 >= 0.8 * -0.032 and 0.1 <= 0.6 * 0.2  #: 80% of the return, 60% of the fall
    assert basket.beats(ours, theirs)


def test_a_basket_that_matches_the_return_with_the_whole_fall_fails() -> None:
    ours, theirs = standing(WHOLE_FALL), standing(RISING)
    assert ours.made == pytest.approx(0.089) and ours.fall == pytest.approx(theirs.fall)
    assert ours.made >= 0.8 * theirs.made and ours.sharpe < theirs.sharpe
    assert not basket.beats(ours, theirs)


def test_an_equal_sharpe_passes_and_the_boundary_is_the_markets_own() -> None:
    same = Standing(0.1, 0.3, 0.5)
    assert basket.beats(same, same)
    assert not basket.beats(Standing(0.1, 0.3, 0.49), same)


def test_judge_fails_fairly_and_loudly() -> None:
    market = [0.01, -0.005] * 15
    assert basket.judge([], [])[0] is Answer.FAULT
    assert basket.judge(HALF_FALL, MARKET)[0] is Answer.THIN
    assert basket.judge(market, market)[0] is Answer.PASS
    worse = [day - 0.02 for day in market]
    assert basket.judge(worse, market)[0] is Answer.FAIL
    with pytest.raises(ValueError, match="beside"):
        basket.judge(market[:-1], market)
    with pytest.raises(ValueError, match="no spread"):
        standing([0.01] * 30)


def _leg(leg: Leg, shares: int, price: int) -> Charges:
    """The desk's costs of one leg at a pound a pound, as `rung.leg` prices them."""
    return rung.leg(YARDSTICK, POUND, shares, leg, Decimal(price), DAY)[1]


def _sold(bought: date, sold: date) -> Verdict:
    """A basket of one trade bought and sold on those days, 50 pounds made."""
    trade = Priced(
        Trade(bought, sold),
        1,
        Decimal(100),
        Decimal(150),
        _leg(Leg.BUY, 1, 100) + _leg(Leg.SALE, 1, 150),
        (bought, sold),
        None,
    )
    window = Cell("breakout_20_10", YARDSTICK, bought, sold)
    return Verdict(Key(window, "code", "x"), "b", (trade,), Decimal(3), Answer.PASS, ())


def _on(*days: date) -> tuple[Bar, ...]:
    """Closes 100, 110, 99, ... on those days: market days +10%, -10%."""
    closes = _bars([100, 110, 99][: len(days)])
    return tuple(replace(b, day=d) for b, d in zip(closes, days, strict=True))


def _against(
    b: Verdict, own: tuple[Bar, ...], market: tuple[Bar, ...], line: Line = YARDSTICK
) -> Against:
    """The market set beside a basket whose line holds `own` bars: its days marked to each close."""
    return Against(line, market, POUND, basket.marked([(b, own)], POUND))


@pytest.mark.usefixtures("eased_off")  #: the first assert is of the switch off
def test_days_pair_the_pounds_each_day_made_with_the_markets_closes_and_grade_waits_for_the_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bars = _on(date(2010, 1, 4), date(2010, 1, 5), date(2010, 1, 6))  #: three London sessions
    b = _sold(bars[1].day, bars[2].day)  #: bought on the second session, a bar before it
    against = _against(b, bars, bars)
    #: one share bought at 100 and sold at 150: +10 to 110 less the buy's cost on the buy's day,
    #: +40 to the sale less its cost: a part of the capital each day, 50 less costs over them
    buying, selling = _leg(Leg.BUY, 1, 100).total, _leg(Leg.SALE, 1, 150).total
    assert basket.days(against, 1) == pytest.approx(
        ([float((10 - buying) / CAPITAL), float((40 - selling) / CAPITAL)], [0.1, -0.1])
    )
    with pytest.raises(basket.Hole, match="no bar before"):  #: a first day with no close before
        basket.days(_against(_sold(bars[0].day, bars[2].day), bars, bars), 1)
    assert basket.grade(b, against, 1) is None  #: off: nothing is asked
    monkeypatch.setattr(verdict, "EASED", True)
    assert (basket.grade(b, against, 1) or (None,))[0] is Answer.THIN


def test_a_baskets_days_are_marked_to_each_close_and_a_holding_shows_the_fall_it_sat_through() -> (
    None
):
    """A market held through a 20% fall and back: the basket's days are its holding's own, a
    worst fall of the market's and a beta near one; booked whole on the sale it showed neither."""
    closes = [100, 100, 90, 80, 100]  #: Monday to Friday, bought on Tuesday's close and held
    bars = tuple(replace(b, day=MONDAY + timedelta(i)) for i, b in enumerate(_bars(closes)))
    shares = int(CAPITAL / 100)
    flat = Priced(
        Trade(bars[1].day, bars[-1].day),
        shares,
        Decimal(100 * shares),
        Decimal(100 * shares),
        _leg(Leg.BUY, shares, 100) + _leg(Leg.SALE, shares, 100),
        (bars[1].day, bars[-1].day),
        None,
    )
    window = Cell("breakout_20_10", YARDSTICK, bars[1].day, bars[-1].day)
    held = Verdict(Key(window, "code", "x"), "b", (flat,), Decimal(3), Answer.PASS, ())
    book = basket.marked([(held, bars)], POUND)
    assert (
        sum(book.values()) == flat.gross - flat.costs.total
    )  #: the days add to the gain, costs and all
    ours, theirs = basket.days(Against(YARDSTICK, bars, POUND, book), 1)
    assert standing(ours).fall > 0.15
    assert standing(ours).fall == pytest.approx(standing(theirs).fall, abs=0.03)
    assert 0.8 < linear_regression(theirs, ours).slope < 1.1


def test_a_sale_on_a_session_whose_market_bar_is_missing_is_a_named_hole_never_the_next_bar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """London is shut on Good Friday and Easter Monday 2010 (2 and 5 April): a sale on Easter
    Monday books to Tuesday's bar. ISF missing Tuesday's bar, an open session, makes a Tuesday
    sale a hole naming ISF and the day, never Wednesday's bar; after its last bar, refused."""
    isf = next(line for line in LINES if line.symbol == "ISF")
    held = _on(date(2010, 3, 31), date(2010, 4, 1), date(2010, 4, 6))  #: Wednesday to Tuesday
    thursday = held[1].day
    own = _on(thursday, date(2010, 4, 5))  #: the US proxy's own sessions: it sold on Easter Monday
    easter = _sold(thursday, date(2010, 4, 5))
    bought, sold = (
        float(c / CAPITAL)
        for c in (-_leg(Leg.BUY, 1, 100).total, 50 - _leg(Leg.SALE, 1, 150).total)
    )
    assert basket.days(_against(easter, own, held, isf), 1) == pytest.approx(
        ([bought, sold], [0.1, -0.1])
    )
    holed = _on(date(2010, 3, 31), thursday, date(2010, 4, 7))  #: no Tuesday bar
    monkeypatch.setattr(verdict, "EASED", True)
    for day in (date(2010, 4, 5), date(2010, 4, 6)):
        sale = _sold(thursday, day)
        against = _against(sale, _on(thursday, day), holed, isf)
        with pytest.raises(basket.Hole, match="ISF holds no bar on 2010-04-06"):
            basket.days(against, 1)
        said, why = basket.grade(sale, against, 1) or (None, "")
        assert said is Answer.FAULT and "ISF holds no bar on 2010-04-06" in why
    with pytest.raises(ValueError, match="no bar on or after"):
        basket.days(_against(easter, own, held[:2], isf), 1)


def test_the_scorecard_rule_over_the_rungs() -> None:
    weak, ok = Answer.THIN, Answer.PASS
    assert verdict.scorecard([ok, weak, Answer.DOUBT], 1.0) == "PASS"
    assert verdict.scorecard([weak, weak, weak], 1.0) == "FAIL"
    assert verdict.scorecard([ok, Answer.FAIL], 1.0) == "FAIL"
    assert verdict.scorecard([ok], 2.1) == "STOP"


def test_a_basket_of_many_lines_is_one_capital_and_no_day_loses_more_than_it() -> None:
    """Two hundred lines each losing 2% of their part on one day: the basket's day is -2%."""
    before, first, day = date(2010, 1, 4), date(2010, 1, 5), date(2010, 1, 6)
    lose = Priced(
        Trade(first, day),
        1,
        Decimal(100),
        Decimal(98),
        _leg(Leg.BUY, 1, 100) + _leg(Leg.SALE, 1, 98),
        (first, day),
        None,
    )
    window = Cell("breakout_20_10", YARDSTICK, first, day)
    pot = Verdict(Key(window, "code", "x"), "b", (lose,) * 200, Decimal(3), Answer.PASS, ())
    flat = tuple(replace(b, day=d) for b, d in zip(_bars([100, 100]), (first, day), strict=True))
    part = (-2 - _leg(Leg.SALE, 1, 98).total) * 200 / (CAPITAL * 200)
    bought = -_leg(Leg.BUY, 1, 100).total * 200 / (CAPITAL * 200)
    got, _ = basket.days(_against(pot, flat, _on(before, first, day)), 200)
    assert got == pytest.approx([float(bought), float(part)]) and min(got) > -1
    with pytest.raises(ValueError, match="never falls past all it holds"):
        standing([0.01, -1.0])


def _world(
    drift: float, pick: Callable[[int, float, float], float]
) -> tuple[tuple[Bar, ...], tuple[Bar, ...], dict[date, Decimal]]:
    """250 sessions: a market with no drift, a line climbing `drift` a day, a basket whose day is
    `pick(n, market's move, line's move)`, its book a part of the one capital."""
    rand = random.Random(7)  # noqa: S311 - a repeatable test walk, not a secret
    days = venues.sessions(YARDSTICK.venue, date(2010, 1, 4), date(2010, 12, 31))[:250]
    moves = [(rand.gauss(0, 0.01), rand.gauss(drift, 0.01)) for _ in days]
    closes: list[list[float]] = [[100.0], [100.0]]
    for m, own in moves:
        closes[0].append(closes[0][-1] * (1 + m))
        closes[1].append(closes[1][-1] * (1 + own))
    dated = (days[0] - timedelta(1), *days)

    def dress(path: list[float]) -> tuple[Bar, ...]:
        return tuple(replace(b, day=d) for b, d in zip(_bars(path), dated, strict=True))

    book = {
        d: CAPITAL * Decimal(pick(n, *mv))
        for n, (d, mv) in enumerate(zip(days, moves, strict=True))
    }
    return dress(closes[0]), dress(closes[1]), book


def test_a_baskets_market_rung_is_read_from_its_pooled_days_beside_its_market() -> None:
    """The real `days`, on a market that drifts nowhere: a basket that earns its edge on top of its
    market's move PASSes; one that only rides its market is never PASS; a pool of climbing lines
    bought at random, though it beats its market, FAILs beside its own lines held equally."""
    gate = ("a rule's basket is judged beside its market: one of its five checks",)
    assert "market" in basket.asked(), gate
    edge = _world(0.0, lambda _n, m, _own: m + 0.004)
    tracks = _world(0.0, lambda _n, m, _own: m)
    random_buy = _world(0.006, lambda n, _m, own: own * (n % 2) - 0.001)
    said = {}
    for name, (shown, line, book) in (("edge", edge), ("tracks", tracks), ("random", random_buy)):
        against = Against(YARDSTICK, shown, POUND, book, ((YARDSTICK, line),))
        said[name] = basket.beaten(against, 1)
    assert said["edge"][0] is Answer.PASS and "standard errors beyond" in said["edge"][1]
    assert said["tracks"][0] is Answer.DOUBT  #: no excess: a bar not cleared, never a pass or unrun
    assert said["random"][0] is Answer.FAIL
    shown, line, book = random_buy
    old = replace(line[0], day=date(1990, 1, 1))  #: a bar before any pound rate, outside the days
    rated = {b.day: Decimal(1) for b in line}
    spy = next(one for one in LINES if one.symbol == "SPY")  #: dollars: a rate is asked of each day
    past = Against(YARDSTICK, shown, rated, book, ((spy, (old, *line)),))
    assert basket.beaten(past, 1)[0] is Answer.FAIL  #: its past is never priced
    market_only = Against(YARDSTICK, shown, POUND, book)
    assert basket.beaten(market_only, 1)[0] is Answer.FAULT  #: no own lines held: named, not PASS
    wide = fit(*basket.days(market_only, 1))
    assert wide.t > 2  #: beside its market alone the random buyer would have passed


def test_a_pools_survival_is_the_lesser_of_its_stress_and_its_resampled_book(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One trade held through a 20% fall and back: its days are `marked`'s, kept a trade at a time,
    each a part of one place; a stress that passes under a resampled fall over the limit FAILs, a
    record too short to draw is THIN, never a PASS."""
    closes = [100, 100, 90, 80, 100]
    bars = tuple(replace(b, day=MONDAY + timedelta(i)) for i, b in enumerate(_bars(closes)))
    shares = int(CAPITAL / 100)
    trade = Priced(
        Trade(bars[1].day, bars[-1].day),
        shares,
        Decimal(100 * shares),
        Decimal(100 * shares),
        _leg(Leg.BUY, shares, 100) + _leg(Leg.SALE, shares, 100),
        (bars[1].day, bars[-1].day),
        None,
    )
    window = Cell("breakout_20_10", YARDSTICK, bars[1].day, bars[-1].day)
    held = Verdict(Key(window, "code", "x"), "b", (trade,), Decimal(3), Answer.PASS, ())
    (days,) = basket.walk([(held, bars)], POUND)
    book = basket.marked([(held, bars)], POUND)
    assert dict(days) == book and [d for d, _ in days] == [b.day for b in bars[1:]]
    ok = (Answer.PASS, "stress held")
    sessions = [b.day for b in bars]
    long = [bars[0].day - timedelta(i) for i in range(700, 0, -1)] + sessions  #: a long market
    said, why = basket.survival([(held, bars)], POUND, long, "r", ok)
    assert said is Answer.THIN and "stress PASS" in why and "resampled THIN" in why
    seen = list[Sequence[book_fall.Held]]()

    def drawn(trades: Sequence[book_fall.Held], *_: object) -> float:
        seen.append(trades)
        return 0.5

    monkeypatch.setattr(book_fall, "worst_fall", drawn)
    monkeypatch.setattr(rung_ci, "BLOCKS", 1)  #: a record of five sessions is enough to draw
    monkeypatch.setattr(rung_ci, "BLOCK", 1)
    said, why = basket.survival([(held, bars)], POUND, sessions, "r", ok)
    assert said is Answer.FAIL and "worst fall 50.0%" in why and "stress PASS" in why
    (one,) = seen[0]  #: its first session's index, then each day's gain a part of its place
    assert one.start == 1
    assert one.days == pytest.approx(tuple(float(g / (CAPITAL / HOLDINGS)) for _, g in days))
    #: by hand: the capital itself held through the fall, so the account's book loses what it lost
    account = book_fall._book([one], 5, HOLDINGS, np.random.default_rng(1))
    assert account[1:] == pytest.approx([float(g / CAPITAL) for _, g in days])
    assert basket.survival([(held, bars)], POUND, sessions, "r", (Answer.FAIL, "x"))[0] is (
        Answer.FAIL
    )


def test_a_baskets_folds_are_read_from_the_one_pooled_daily_book() -> None:
    """Two lines whose trades fall on different days: the basket's folds are the one summed daily
    book's, the same days the retail rung reads, and its trades the lines' buys together."""
    days = venues.sessions(YARDSTICK.venue, date(2010, 1, 4), date(2017, 12, 31))
    bars = tuple(replace(b, day=d) for b, d in zip(_bars([100] * len(days)), days, strict=True))
    shares = int(CAPITAL / 100)

    def line(bought: date, sold: date, price: int) -> tuple[Verdict, tuple[Bar, ...]]:
        trade = Priced(
            Trade(days[days.index(bought) - 1], sold),  #: decided a session before its fill
            shares,
            Decimal(100 * shares),
            Decimal(price * shares),
            _leg(Leg.BUY, shares, 100) + _leg(Leg.SALE, shares, price),
            (bought, sold),
            None,
        )
        window = Cell("breakout_20_10", YARDSTICK, days[0], days[-1])
        return Verdict(Key(window, "code", "x"), "b", (trade,), Decimal(3), Answer.PASS, ()), bars

    held = [line(days[400], days[410], 90), line(days[800], days[810], 90)]
    book = basket.marked(held, POUND)
    assert len(book) > 20 and min(book.values()) < 0
    answer, why = ladder_table.book_folds(held, book)
    marks = dict.fromkeys(days, Decimal(0)) | dict(book)
    want = folds.pool_book(days[0], days[-1], marks, [days[399], days[799]], 2, verdict.FOLDS)
    assert (answer, why) == (want.answer, want.reason) and want.traded == 2


def test_a_rule_with_a_named_weather_is_judged_on_that_weathers_trades_alone() -> None:
    """A planted rule earns only after up days: pooled whole it fails, pooled in its named weather
    it passes; the label a trade reads is the last before its buy, never a later close."""
    pound = replace(FREE, commission=Decimal(1))
    days = [date(2024, 1, 2) + timedelta(days=2 * n) for n in range(80)]
    labels = {d - timedelta(days=1): "up" if n % 2 else "down" for n, d in enumerate(days)}
    trades = tuple(
        Priced(
            Trade(d, d), 1, Decimal(100),
            Decimal(100) + (Decimal(2 + n % 3) if n % 2 else Decimal(-4 - n % 3)), pound,
            (d, d), None,
        )
        for n, d in enumerate(days)
    )  # fmt: skip
    window = Cell("triple_ema_stack", YARDSTICK, days[0], days[-1])
    whole = rung.verdict(Key(window, "code", "x"), trades)
    kept = basket.weathered([whole], "up", labels)
    assert (basket.pool([whole]).answer, basket.pool(kept).answer) == (Answer.FAIL, Answer.PASS)
    assert len(kept[0].trades) == 40
    assert (
        weather.decided(labels, days[1]) == "up"
        and weather.decided(labels, date(2023, 1, 1)) is None
    )
    later = {**labels, days[-1] + timedelta(days=1): "down"}  # a later label changes nothing
    assert basket.weathered([whole], "up", later)[0].trades == kept[0].trades


def test_a_basket_of_a_rule_whose_figure_misses_its_authors_is_doubt_and_never_every(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_lab_reproduce import AT_CLOSE, _figure
    from test_lab_reproduce import _bars as author

    from lab import reproduce
    from lab.reproduce import Fill

    monkeypatch.setattr(verdict, "SHARPE_STOP", 99.0)
    missed = reproduce.reproduce(_figure(Fill.NEXT_OPEN, *AT_CLOSE), author())
    lines = [replace(_line_verdict(s), reproduced=(missed,)) for s in LINE_NAMES]
    for said in ("PASS", verdict.INCUBATE):
        monkeypatch.setattr(verdict, "five_checks", lambda *_, said=said: said)
        row = basket.row(7, RULE, lines, 50, Answer.PASS, None, UNRUN)
        assert row["answer"] == "DOUBT" and row["every"] is False
    assert row["rungs"]["reproduce"][0] == "WEAK" and "missed by" in row["rungs"]["reproduce"][1]
    assert row["answer"] == "DOUBT" and row["every"] is False
