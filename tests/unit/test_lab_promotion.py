"""Before paper and after it: no candidate without the ladder's pass and a kill condition
written first, and none promoted but on thirty effective paper trades, net positive."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from last_year import answered
from test_lab_basket import CALM, LINE_NAMES, _line_verdict
from test_lab_rung import FREE

from desk import incubation
from desk.book import RoundTrip
from desk.broker import Fill
from desk.command import CAPITAL
from desk.incubation import INC
from desk.lines import LINES
from desk.orders import HOLDINGS, Settings
from desk.rounds import KILLED_ON
from lab import (
    basket,
    judge_final,
    ladder,
    ladder_set_epon,
    promotion,
    search_door,
    trials,
    verdict,
)
from lab.basket import NAME as BASKET
from lab.judge_strategies import THE_FOUR
from lab.plan_cards import rendered
from lab.promotion import Candidate, Incubating, Kill, Standing, Yes
from lab.rung import Answer
from lab.verdict import NO_FIGURE

RULE, DAY, SET = "breakout_20_10", date(2026, 1, 1), 100  #: SET: trials its register holds


def _row(rule: str = RULE, answer: str = "PASS", **rungs: str) -> dict[str, Any]:
    """The ladder's row for the rule's basket: every rung asked of it passed, but those given."""
    named = dict.fromkeys(basket.asked(), "PASS") | rungs
    said = {name: [one, f"{name}'s reason"] for name, one in named.items()}
    said["survival"][1] = f"worst fall 9.0%, books of {HOLDINGS} places"
    line = {"cell": [rule, *basket.NAME], "rungs": said, "answer": answer, "trials": SET}
    return line | {"every": True, "unrun": {}}


ON_PAPER = Candidate(_row(), DAY, Kill(Decimal(300), 4), SET, HOLDINGS)
TWO = Candidate(_row(), DAY, Kill(Decimal(300), 2), SET, HOLDINGS)


def _buy(day: int, line: str = "VUSA", rule: str = RULE, order: int | None = None) -> Fill:
    """Ten shares bought so many days after the declaration, on the order decided that day
    (or, for an order filled over several days, on the day given)."""
    on = DAY + timedelta(day)
    made = f"{DAY + timedelta(day if order is None else order):%Y%m%d}-{rule}-{line}"
    return Fill(f"b{day}{line}", made, line, 10, Decimal(100), on)


def _trip(
    bought: int,
    sold: int,
    profit: str,
    line: str = "VUSA",
    rule: str = RULE,
    order: int | None = None,
) -> RoundTrip:
    """A round trip of the desk's book: ten shares bought and sold on those days."""
    sell = Fill(f"s{sold}{line}", "a-sale", line, -10, Decimal(100), DAY + timedelta(sold))
    return RoundTrip(_buy(bought, line, rule, order), sell, Decimal(profit), FREE, Decimal(profit))


def _run(*profits: str, start: int = 1) -> list[RoundTrip]:
    """One trade after another, each held two days, none held with another."""
    return [_trip(start + 3 * n, start + 3 * n + 1, p) for n, p in enumerate(profits)]


def _stand(
    trips: Sequence[RoundTrip], held: Sequence[Fill] = (), on: Candidate = ON_PAPER
) -> Standing:
    """The standing on a ledger of these round trips' fills, and of buys still held."""
    return promotion.standing(on, [*(trip.buy for trip in trips), *held], trips)


def test_no_candidate_without_the_ladders_pass_and_a_kill_condition_that_can_bite() -> None:
    #: a line claiming a pass its own rungs do not give (a thin worst fold, the market
    #: failed), a line that says less, one short of a named rung, one listing unrun rungs
    thin, beaten = _row(years="THIN"), _row(answer="THIN", market="FAIL")
    del (short := _row())["rungs"]["market"]
    unrun = _row() | {"unrun": {"costs": "declares no rung"}}
    faber = _row("faber_tactical") | {"unrun": {"reproduce": NO_FIGURE}}
    #: the five checks alone read: the old rungs, failed, change nothing; one short of any
    #: check never
    assert Candidate(_row(regime="FAIL", ci="FAIL"), DAY, ON_PAPER.kill, SET, HOLDINGS).rule == RULE
    hard = [_row(**{name: "WEAK"}) for name in basket.asked()]
    hard += [
        _row(luck="DOUBT"),
        _row(survival="FAIL"),
        _row() | {"every": False},
        _row(costs="FAIL"),
    ]
    del (silent := _row())["unrun"]  #: a line that does not say what was unrun
    for row in (
        thin,
        beaten,
        _row(answer="DOUBT"),
        _row(answer="INCUBATE"),
        short,
        unrun,
        faber,
        silent,
        *hard,
    ):
        with pytest.raises(ValueError, match="has not passed the ladder"):
            Candidate(row, DAY, ON_PAPER.kill, SET, HOLDINGS)
    for judged, register in ((SET, SET + 1), (None, 0), (SET, 0)):
        with pytest.raises(ValueError, match=f"judged against {judged} trials, .* {register}"):
            Candidate(_row() | {"trials": judged}, DAY, ON_PAPER.kill, register, HOLDINGS)
    with pytest.raises(ValueError, match="no strategy of the desk's"):
        Candidate(_row("a_hunch"), DAY, ON_PAPER.kill, SET, HOLDINGS)
    #: the condition is written before the first paper buy, sold since or still held
    for early in ([_trip(0, 3, "50")], []):
        with pytest.raises(ValueError, match="bought on .* not after its kill condition"):
            _stand(early, held=[_buy(0, "ISF")])
    assert _stand([], held=[_buy(0, rule="trend_50_200")]).trades == 0, "another rule's buy"
    again = [_trip(3, 4, "50", order=3), _trip(5, 9, "50", order=3)]
    with pytest.raises(ValueError, match="bought again on .* after a sale"):
        _stand(again)
    assert (
        _stand([_trip(3, 5, "50", order=3), again[1]]).trades == 1
    ), "the day it sold is not after"
    with pytest.raises(ValueError, match="more shares sold than the fills given bought"):
        promotion.standing(ON_PAPER, [], _run("50"))


def test_a_candidate_declares_its_kill_numbers() -> None:
    """STR-17: before paper the plan names each graduate with both kill numbers, a fall no deeper
    than the desk's AG-05 and a row of losers; either missing or out of bounds, no paper day."""
    plan = f"- [ ] its box {{graduate: {RULE}; declared: {DAY}; fall: 300; losers: 4}}\n"
    assert promotion.named(plan)[RULE][1] == Kill(Decimal(300), 4), "both numbers, the plan's"
    ceiling = Settings(CAPITAL).peak_fall * CAPITAL  #: the desk's AG-05, read, never typed
    for fall in ("0", "-1", "NaN", "Infinity", str(ceiling + 1)):
        with pytest.raises(ValueError, match=f"a fall of .* to {ceiling}, the desk's AG-05"):
            Kill(Decimal(fall), 4)
    assert Kill(ceiling, 1).fall == ceiling, "the desk-wide stop's own fall is the loosest"
    with pytest.raises(ValueError, match="losing trades in a row"):
        Kill(Decimal(300), 0)
    for wrong, said in (
        (plan.replace("300", "9" * 9), "a fall of"),
        (plan.replace("losers: 4", "losers: 0"), "losing trades in a row"),
        (plan.replace("fall: 300; ", ""), "a graduate is named as"),
        (plan.replace("; losers: 4", ""), "a graduate is named as"),
    ):
        with pytest.raises(ValueError, match=said):
            promotion.named(wrong)


def test_a_graduate_is_named_in_the_plan_with_its_kill_condition() -> None:
    plan = f"- [ ] its box {{graduate: {RULE}; declared: {DAY}; fall: 300; losers: 4}}\n"
    assert promotion.graduate(plan, _row(), SET) == ON_PAPER, "the plan's day and condition"
    with pytest.raises(ValueError, match=f"{RULE} is not named in the plan with its kill"):
        promotion.graduate(plan.replace(RULE, "trend_50_200"), _row(), SET)
    with pytest.raises(ValueError, match="has not passed the ladder"):
        promotion.graduate(plan, _row(answer="THIN"), SET)  #: named is no pass
    for wrong, said in (
        (plan * 2, "named twice"),
        (plan.replace(RULE, "a_hunch"), "no strategy of the desk's"),
        (plan.replace(f"{DAY}", "1 Jan"), "a graduate is named as"),
    ):
        with pytest.raises(ValueError, match=said):
            promotion.named(wrong)
    desk = rendered(Path(__file__).parents[2])
    assert set(promotion.named(desk)) <= promotion.RULES, "the desk's own plan reads whole"


def test_promoted_only_on_thirty_effective_paper_trades_net_positive() -> None:
    few = _stand(_run(*["50"] * 29))
    assert (few.answer, few.trades, few.effective) == (Answer.THIN, 29, 29)
    assert few.profit == 1450 and _stand([]).answer is Answer.THIN, "not begun is not failed"
    won = _stand(_run(*["50", "-40"] * 15))
    assert (won.answer, won.effective, won.killed) == (Answer.PASS, 30, None)
    #: thirty trades that made nothing, to the penny, are not net positive: kept on paper
    flat = _stand(_run(*["50", "-50"] * 15))
    assert (flat.answer, flat.profit) == (Answer.DOUBT, Decimal(0))
    assert _stand(_run(*["50", "-50"] * 15, "0.01")).answer is Answer.PASS
    assert _stand(_run(*["50", "-50"] * 15, "0.004")).answer is Answer.DOUBT
    #: another rule's trades, however many, are not this candidate's
    others = [_trip(1 + 3 * n, 2 + 3 * n, "50", rule="trend_50_200") for n in range(30)]
    mixed = _stand(_run(*["50"] * 29) + others)
    assert (mixed.answer, mixed.trades, mixed.profit) == (Answer.THIN, 29, Decimal(1450))


def test_trades_held_together_are_one_bet_and_an_order_filled_in_parts_one_trade() -> None:
    #: forty winners on forty lines, all held over the same days: one bet, forty times
    one = _stand([_trip(1, 5, "50", line=f"L{n}") for n in range(40)])
    assert (one.answer, one.trades, one.effective) == (Answer.THIN, 40, 1)
    #: sold on the morning another is bought: that day is shared, so still one bet
    touching = [_trip(1, 4, "50"), _trip(4, 6, "50", line="IUKD"), _trip(7, 8, "50")]
    assert _stand(touching).effective == 2
    #: the most that can be chosen apart, whatever order the book gives them in: a long
    #: trade held over two short ones leaves two bets, not one
    over = [_trip(1, 9, "50", line="IUKD"), _trip(6, 8, "50"), _trip(2, 3, "50", line="ISF")]
    assert [_stand(o).effective for o in (over, over[::-1])] == [2, 2]
    #: an order sold in three parts is three round trips and one trade: its parts lose
    #: together once, never three losers in a row
    split = _stand([_trip(1, 2, "-10")] * 3 + _run("-10", "-10", start=4))
    assert (split.trades, split.profit, split.killed) == (3, Decimal(-50), None)
    #: ten shares bought at once and sold as three and seven: a trade when the seven are sold
    three, seven = (
        replace(trip, buy=replace(trip.buy, quantity=shares))
        for trip, shares in ((_trip(1, 2, "-1"), 3), (_trip(1, 3, "-1"), 7))
    )
    sales = ([three], [three, seven])
    assert [promotion.standing(ON_PAPER, [_buy(1)], s).trades for s in sales] == [0, 1]
    #: bought over two days and sold over two, it was held from the first to the last
    long = [_trip(3, 6, "50", order=3), _trip(5, 9, "50", order=3)]
    assert _stand([*long, _trip(1, 2, "50", line="ISF")]).effective == 2
    assert [_stand([*long, _trip(a, a + 1, "50", line="ISF")]).effective for a in (3, 7)] == [1, 1]
    #: an order with shares still held is no trade yet, though its sales' money is counted
    rest = _buy(1, "ISF")
    part = _stand([_trip(1, 2, "-20", line="ISF"), *_run(*["50"] * 29, start=4)], held=[rest])
    assert (part.answer, part.trades, part.effective) == (Answer.THIN, 29, 29)
    assert part.profit == 1430
    sold = [_trip(1, 2, "-20", line="ISF"), _trip(1, 3, "5", line="ISF")]
    whole = _stand([*sold, *_run(*["50"] * 29, start=4)])
    assert (whole.answer, whole.trades, whole.effective) == (Answer.PASS, 30, 30)


def test_the_kill_condition_written_first_kills_and_nothing_after_revives() -> None:
    #: up 200, then down 300 from that highest point, exactly: killed on the day it got there
    fell = _stand(_run("200", "-100", "90", "-290", *["500"] * 40))
    assert fell.answer is Answer.FAIL and fell.trades == 44 and fell.profit == 19900
    assert fell.killed == f"by {DAY + timedelta(11)} it had fallen 300.00 from its highest point"
    near = _stand(_run("200", "-100", "90", "-289.99", *["500"] * 40))
    assert (near.answer, near.killed) == (Answer.PASS, None), "a penny short of its fall"
    #: a fall is measured from nothing made when it has never been ahead
    assert _stand(_run("-150", "10", "-160")).killed is not None
    #: half an order sold 300 down kills on the money, and the rest sold well does not revive
    half = [_trip(1, 2, "-300", line="ISF")]
    for later, held in ([], [_buy(1, "ISF")]), ([_trip(1, 20, "400", line="ISF")], []):
        dead = _stand([*half, *later], held=held)
        assert dead.answer is Answer.FAIL and dead.killed is not None
        assert str(DAY + timedelta(2)) in dead.killed
    #: four losers in a row kill; three, a flat trade, and three more do not
    losers = _run("-1", "-1", "-1", "-1", "900")
    row = _stand(losers)
    assert row.answer is Answer.FAIL
    #: the day's run is given the killed strategies, the living left out
    alive = Candidate(_row("trend_50_200"), DAY, ON_PAPER.kill, SET, HOLDINGS)
    fills = [trip.buy for trip in losers]
    assert promotion.killed([ON_PAPER, alive], fills, losers) == {RULE}
    assert promotion.killed([TWO, alive], fills, losers[4:]) == frozenset()
    assert row.killed == f"by {DAY + timedelta(11)} it had lost 4 trades in a row"
    assert _stand(_run(*["-1"] * 3, "0", *["-1"] * 3)).killed is None
    #: the row is read in the order the ledger sold them, within a day too, and a part
    #: sold at a loss is no loser until its order is whole
    first, lost, gained = _trip(1, 2, "-1"), _trip(6, 9, "-1"), _trip(5, 9, "9", line="ISF")
    assert _stand([first, lost, gained], on=TWO).killed is not None
    assert _stand([first, gained, lost], on=TWO).killed is None
    assert _stand([first, lost], held=[_buy(6)], on=TWO).killed is None
    #: an order's parts win or lose as one, and it takes its place when its last part sells
    assert _stand([first, _trip(5, 8, "30"), _trip(5, 9, "-20")], on=TWO).killed is None
    apart = [_trip(5, 9, "-5", line="IUKD"), gained, _trip(5, 9, "-5", line="IUKD")]
    assert _stand([first, *apart], on=TWO).killed is None
    #: a ledger that kept its fills out of the days' order is read in the days' order
    assert _stand([_trip(4, 5, "9"), _trip(7, 8, "-1"), first], on=TWO).killed is None
    late = _stand([_trip(7, 8, "-100"), _trip(1, 2, "100"), _trip(4, 5, "-200")])
    assert late.killed == f"by {DAY + timedelta(8)} it had fallen 300.00 from its highest point"
    #: a day's sales are read together for the fall: neither's loss alone is a fall that day
    day = [_trip(1, 5, "-400"), _trip(2, 5, "450", line="IUKD")]
    assert [_stand(d).killed for d in (day, day[::-1])] == [None, None]
    #: whichever part is met first is the one named
    both = _stand([first, _trip(4, 5, "-299"), _trip(7, 8, "-1")], on=TWO)
    assert both.killed == f"by {DAY + timedelta(5)} it had fallen 300.00 from its highest point"
    rowed = _stand([first, _trip(4, 5, "-1"), _trip(7, 8, "-298")], on=TWO)
    assert rowed.killed == f"by {DAY + timedelta(5)} it had lost 2 trades in a row"


def test_an_old_row_without_its_authors_figure_is_never_promoted() -> None:
    #: O95 I9: since 26 Nov a rule no author's test binds is judged on determinism
    #: (`verdict.DETERMINED`); a row written before then says its reproduction was never run
    #: (`verdict.NO_FIGURE`), and a rule never seen to give one verdict twice goes not to paper
    owed = {"unrun": {"reproduce": NO_FIGURE}}
    for old in (RULE, "donchian_fade_chop", "faber_tactical"):
        with pytest.raises(ValueError, match="has not passed the ladder: unrun"):
            Candidate(_row(old) | owed, DAY, ON_PAPER.kill, SET, HOLDINGS)
    assert Candidate(_row(RULE), DAY, ON_PAPER.kill, SET, HOLDINGS).strategy == RULE


def test_the_pooled_basket_is_what_is_judged_and_a_line_alone_promotes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Easing 2 as registered (R-RUNNER-225, O193): the rule's lines pooled, set beside their
    market, are the row that decides, asked the five checks and no other rung."""
    monkeypatch.setattr(verdict, "EASED", True)
    monkeypatch.setattr(basket, "grade", lambda *_: (Answer.PASS, "planted"))
    monkeypatch.setattr(basket, "_marked_days", lambda *_: ((Answer.PASS, ""),) * 2)
    calm, market = (
        [_line_verdict(s, CALM) for s in LINE_NAMES],
        basket.Against(LINES[0], (), {}, {}),
    )
    kill, looks = ON_PAPER.kill, 50
    ran, survived = basket.LadderRungs(()), (Answer.PASS, "planted")
    won = basket.row(7, RULE, calm, looks, Answer.PASS, market, ran, survived)
    assert (won["answer"], won["unrun"], verdict.goes(won)) == ("PASS", {}, True)
    assert set(basket.asked()) <= set(won["rungs"])
    #: a line alone, every rung passed on it, promotes nothing
    for cell in ([RULE, "VUSA", "LSE"], [RULE]):
        with pytest.raises(ValueError, match="a line alone promotes nothing"):
            Candidate(_row() | {"cell": cell}, DAY, kill, looks, HOLDINGS)


def test_a_five_check_pass_is_a_candidate_at_its_monte_carlo_size_and_no_larger() -> None:
    ran = basket.LadderRungs(())
    kill, looks = ON_PAPER.kill, 50
    calm = [_line_verdict(s, CALM) for s in LINE_NAMES]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(verdict, "EASED", True)
        patch.setattr(basket, "grade", lambda *_: (Answer.PASS, "planted"))
        patch.setattr(basket, "_marked_days", lambda *_: ((Answer.PASS, ""),) * 2)
        market = basket.Against(LINES[0], (), {}, {})
        survived = (Answer.PASS, f"worst fall 9.0%, books of {HOLDINGS} places")
        won = basket.row(7, RULE, calm, looks, Answer.PASS, market, ran, survived)
    assert won["answer"] == "PASS" and promotion.passed_size(won) == HOLDINGS
    assert Candidate(won, DAY, kill, looks, HOLDINGS).size == HOLDINGS
    assert Candidate(won, DAY, kill, looks, 1).size == 1, "a smaller size is allowed"
    for size in (HOLDINGS + 1, 0):
        with pytest.raises(ValueError, match=f"{size} places, its Monte Carlo passed at"):
            Candidate(won, DAY, kill, looks, size)
    silent = {**won, "rungs": {**won["rungs"], "survival": ["PASS", "no places said"]}}
    with pytest.raises(ValueError, match="names no places"):
        Candidate(silent, DAY, kill, looks, 1)


def test_an_incubate_row_is_promoted_only_on_its_paper_record_and_his_yes() -> None:
    #: easing 3 (R-RUNNER-225): the ladder's INCUBATE is no pass; the record is its own book
    #: line's (`desk/incubation.py`: inc_ before the rule's name), thirty effective, net positive
    inc = INC + RULE
    basket = _row(answer="INCUBATE") | {"cell": [RULE, *BASKET], "every": False}
    young = Incubating(basket, DAY, ON_PAPER.kill, SET)
    assert young.strategy == inc
    won = [_trip(1 + 3 * n, 2 + 3 * n, p, rule=inc) for n, p in enumerate(["50", "-40"] * 15)]
    fills, last = [trip.buy for trip in won], won[-1].sell.day
    yes = Yes(RULE, last, "Yes, promote it")
    assert promotion.promoted(young, fills, won, yes)
    assert not promotion.promoted(young, fills, won, None), "the record alone, without his yes"
    #: his yes alone: no record, a thin one, one not a penny ahead, the desk's own rule's trades
    flat = [replace(trip, profit=Decimal(0)) for trip in won]
    desks = _run(*["50", "-40"] * 15)
    for record in ([], won[:29], flat, desks):
        bought = [trip.buy for trip in record]
        assert not promotion.promoted(young, bought, record, yes), len(record)
    #: a yes for another rule, or given before the record he said it to was good, is no yes
    assert not promotion.promoted(young, fills, won, replace(yes, rule="trend_50_200"))
    assert not promotion.promoted(young, fills, won, replace(yes, said=last - timedelta(1)))
    #: killed by its own condition after his yes: nothing revives it, his yes neither
    dead = [*won, *(_trip(100 + 3 * n, 101 + 3 * n, "-1", rule=inc) for n in range(4))]
    assert not promotion.promoted(young, [trip.buy for trip in dead], dead, yes)
    with pytest.raises(ValueError, match="his own words"):
        Yes(RULE, last, " ")
    #: only the ladder's INCUBATE on the pooled basket incubates: a line alone, a PASS (it is a
    #: candidate), a FAIL, a hunch, a row judged at fewer trials than its register holds
    alone = basket | {"cell": [RULE, "VUSA", "LSE"]}
    for row in (alone, basket | {"answer": "PASS"}, basket | {"answer": "FAIL"}):
        with pytest.raises(ValueError, match="is not the ladder's INCUBATE on its pooled basket"):
            Incubating(row, DAY, ON_PAPER.kill, SET)
    with pytest.raises(ValueError, match="no strategy of the desk's"):
        Incubating(basket | {"cell": ["a_hunch", *BASKET]}, DAY, ON_PAPER.kill, SET)
    with pytest.raises(ValueError, match=f"judged against {SET} trials, .* {SET + 1}"):
        Incubating(basket, DAY, ON_PAPER.kill, SET + 1)
    with pytest.raises(ValueError, match="has not passed the ladder"):
        Candidate(
            basket, DAY, ON_PAPER.kill, SET, HOLDINGS
        )  #: INCUBATE never goes on as a candidate


def test_an_incubate_row_with_a_rung_unrun_never_goes_on_paper() -> None:
    #: canon B6: a basket whose rungs the ladder never ran is not incubated, nor one silent on it
    basket = _row(answer="INCUBATE") | {"every": False}
    with pytest.raises(ValueError, match="has not passed the ladder: unrun .*'ci'"):
        Incubating(basket | {"unrun": {"ci": "not said"}}, DAY, ON_PAPER.kill, SET)
    del (silent := dict(basket))["unrun"]
    with pytest.raises(ValueError, match="has not passed the ladder: no rungs unrun said"):
        Incubating(silent, DAY, ON_PAPER.kill, SET)


def test_a_strategy_under_its_promised_range_two_weeks_running_is_paused_by_name() -> None:
    floor = promotion.promised_floor([Decimal(w) for w in (80, 100, 120, 90, 110)])
    assert Decimal(60) < floor < Decimal(100)
    made = ("100", "100", "100", "-50", "-50")
    trips = [_trip(5 + 7 * n, 5 + 7 * n, p) for n, p in enumerate(made)]

    def week(n: int) -> date:
        return DAY + timedelta(7 * n + 10)  # the Sunday ending paper week n

    assert promotion.fading(RULE, floor, trips[:4], DAY, week(3)) is None
    assert promotion.fading(RULE, floor, trips, DAY, week(3)) is None
    paused = promotion.fading(RULE, floor, trips, DAY, week(4))
    assert paused is not None and RULE in paused and "-50.00" in paused and "2026-02-02" in paused
    assert promotion.fading(RULE, floor, [], DAY, week(0)) is None
    assert promotion.fading(RULE, floor, [], DAY, week(1)) is not None  # silent after promotion
    other = promotion.fading("other_rule", floor, trips, DAY, week(4))
    assert other is not None and "-50.00" not in other  # only its own sales are read


def test_a_killed_candidate_is_the_one_name_the_killed_file_holds(tmp_path: Path) -> None:
    #: R-RUNGS-7: the plan's graduates, each on the ladder's basket line that passes it, judged
    #: on the ledger; the one past its fall (up 200, then 300 under it) is the file's one name
    rows, plan = _basket_lines(tmp_path), _plan(RULE, "trend_50_200")
    on_paper = promotion.graduates(plan, tmp_path)
    assert on_paper == (ON_PAPER, replace(ON_PAPER, ladder=rows[1]))
    for refused in ("faber_tactical", "darvas_box"):  #: a line that fails it, or none
        with pytest.raises(ValueError, match=f"{refused}.* passed by no basket line"):
            promotion.graduates(plan.replace(RULE, refused), tmp_path)
    ledger = [*_run("200", "-100", "90", "-290"), _trip(20, 21, "50", rule="trend_50_200")]
    fell = promotion.killed(on_paper, [trip.buy for trip in ledger], ledger)
    promotion.keep(tmp_path, fell)
    assert (tmp_path / KILLED_ON).read_text(encoding="utf-8") == f"{RULE}\n"
    promotion.keep(tmp_path, frozenset())  #: none killed: the file holds no name, never stale
    assert (tmp_path / KILLED_ON).read_text(encoding="utf-8") == ""


def _basket_lines(home: Path) -> list[dict[str, Any]]:
    """The old ladder's basket lines in home: two passing, faber_tactical's THIN, its register."""
    results = home / ladder.FOLDER / f"{ladder_set_epon.EPON.stem}.jsonl"
    results.parent.mkdir()
    rows = [_row(), _row("trend_50_200"), _row("faber_tactical", answer="THIN")]
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    trials.start(register := results.with_suffix(".trials.jsonl"))
    trials.ask(register, ladder_set_epon.EPON.question)
    trials.enter(register, ladder_set_epon.EPON.question, [f"trial {n}" for n in range(SET)])
    return rows


def _plan(*rules: str) -> str:
    """The plan naming these graduates, each declared on DAY with the same kill condition."""
    return "".join(f"{{graduate: {r}; declared: {DAY}; fall: 300; losers: 4}}\n" for r in rules)


def test_a_new_ladder_pass_graduates_a_plan_rule_and_without_one_nothing_changes(
    tmp_path: Path,
) -> None:
    #: G3: a plan graduate no basket line passes is a candidate on the new ladder's PASSED
    #: (`judge_final.record`); a PAPER TRIAL is never one; no verdicts file: exactly as before
    rows, kill = _basket_lines(tmp_path), Kill(Decimal(300), 4)
    before = (ON_PAPER, replace(ON_PAPER, ladder=rows[1]))
    assert promotion.graduates(_plan(RULE, "trend_50_200"), tmp_path) == before
    assert incubation.handed(tmp_path) == ()  #: today's paper book: the switch off
    at, ok = datetime(2026, 12, 20), judge_final.Said(True)
    for rule, said in (("darvas_box", "PASSED"), ("faber_tactical", "PAPER_TRIAL")):
        got = judge_final.Final(judge_final.Verdict[said], (), None)
        judge_final.record(tmp_path, rule, got, {"luck": ok}, at)
        answered(tmp_path, rule)
    judge_final.record(tmp_path, RULE, judge_final.Final(judge_final.Verdict.PASSED, (), 1), {}, at)
    on_paper = promotion.graduates(_plan(RULE, "trend_50_200", "darvas_box"), tmp_path)
    assert on_paper == (*before, promotion.Judged("darvas_box", DAY, kill))
    with pytest.raises(ValueError, match="faber_tactical.* passed by no basket line"):
        promotion.graduates(_plan("faber_tactical"), tmp_path)
    assert incubation.handed(tmp_path) == ()  #: a verdict never switches paper on by itself
    made = ("200", "-100", "90", "-290")
    ledger = [_trip(1 + 3 * n, 2 + 3 * n, p, rule="darvas_box") for n, p in enumerate(made)]
    fell = promotion.killed(on_paper, [trip.buy for trip in ledger], ledger)
    assert fell == frozenset({"darvas_box"})


def test_a_board_strategy_the_final_judge_passed_is_named_by_promotion_by_the_boards_own_name(
    tmp_path: Path,
) -> None:
    """Root-blocker row 333: a board strategy ('trend blend') the plan names and the final judge
    passed is a candidate by the board's own name; a refused one, and an unknown name, are not."""
    passer, refused = list(THE_FOUR)[:2]
    at, plan = datetime(2026, 12, 20), _plan(passer, refused)
    assert set(promotion.named(plan)) == {passer, refused}
    yes = judge_final.Final(judge_final.Verdict.PASSED, (), 1)
    judge_final.record(tmp_path, passer, yes, {}, at)
    answered(tmp_path, passer)
    no = judge_final.Final(judge_final.Verdict.REFUSED, ("costs",), None)
    judge_final.record(tmp_path, refused, no, {}, at)
    kill = Kill(Decimal(300), 4)
    assert promotion.graduates(_plan(passer), tmp_path) == (promotion.Judged(passer, DAY, kill),)
    with pytest.raises(ValueError, match=f"{refused}.* passed by no basket line"):
        promotion.graduates(plan, tmp_path)
    with pytest.raises(ValueError, match="no strategy of the desk's"):
        promotion.named(_plan("trend nowhere"))


def test_a_rule_of_the_frozen_list_the_final_judge_passed_is_named_by_promotion_by_its_own_name(
    tmp_path: Path,
) -> None:
    """A rule of the frozen strategy list ('permanent trend') the plan names and the final judge
    passed is a candidate by its own name; one of the list the judge did not pass is refused by
    name, and a name no list holds is still no strategy of the desk's."""
    passer, other = "permanent trend", "winter"
    assert {passer, other} <= set(search_door.names())
    assert set(promotion.named(_plan(passer, other))) == {passer, other}
    yes = judge_final.Final(judge_final.Verdict.PASSED, (), 1)
    judge_final.record(tmp_path, passer, yes, {}, datetime(2026, 12, 22))
    answered(tmp_path, passer)
    kill = Kill(Decimal(300), 4)
    assert promotion.graduates(_plan(passer), tmp_path) == (promotion.Judged(passer, DAY, kill),)
    with pytest.raises(ValueError, match=f"{other}.* passed by no basket line"):
        promotion.graduates(_plan(passer, other), tmp_path)
    with pytest.raises(ValueError, match="no strategy of the desk's"):
        promotion.named(_plan("permanent nowhere"))


def test_a_strategy_the_final_judge_put_on_trial_is_named_for_the_small_paper_line_and_no_other(
    tmp_path: Path,
) -> None:
    """A kept paper trial named in the plan is given its own small line, size and kill condition; a
    refused strategy is not, and a trial is never a graduate nor counted as passed."""
    at = datetime(2026, 12, 21)
    near = {
        "costs": judge_final.Said(True, 1.0, 0.5),
        "luck": judge_final.Said(False, 2.5, 3.16),
        "survival": judge_final.Said(True, size=0.5),
        "walk": judge_final.Said(False, 2.4, 3.16),
    }
    got = judge_final.final(near, near)
    assert got.verdict is judge_final.Verdict.PAPER_TRIAL
    judge_final.record(tmp_path, "dual momentum", got, near, at)
    far = {"luck": judge_final.Said(False, 1.0, 3.16), "costs": judge_final.Said(False)}
    judge_final.record(tmp_path, "trend blend", judge_final.final(far, far), far, at)
    plan = "{{{}: {}; declared: 2026-12-13; fall: 100; losers: 5}}"
    (one,) = promotion.on_trial(plan.format("incubate", "dual momentum"), tmp_path)
    assert (one.strategy, one.size) == (INC + "dual momentum", 0.5)
    assert (one.declared, one.kill) == (date(2026, 12, 13), Kill(Decimal(100), 5))
    with pytest.raises(ValueError, match="trend blend"):
        promotion.on_trial(plan.format("incubate", "trend blend"), tmp_path)
    with pytest.raises(ValueError, match="dual momentum"):
        promotion.graduates(plan.format("graduate", "dual momentum"), tmp_path)
    assert judge_final.passed_strategies(tmp_path / judge_final.VERDICTS) == ()
