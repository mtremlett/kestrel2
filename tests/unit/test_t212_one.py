"""Contract tests for desk.t212_one: one instruction for a holding at a look, and each way the
messages contradicted each other on 22 Dec 2026, one small life each. The thousands of random
lives are tests/unit/test_t212_lives.py."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk.store import Bar
from desk.t212_dip import Gap
from desk.t212_one import Kind, Mind, One, Seen, decide, tick, utter
from desk.t212_track import Holding, Plan, shown

AT, D = datetime(2026, 12, 21, 10, 0, tzinfo=UTC), Decimal
HELD = Holding("X", "TST", D(10), D(100), date(2026, 12, 1), "GBP")
GAP = Gap(AT.date(), D(100), D(106), D(110))


def _plan(swing: str = "97", reached: int = 0) -> Plan:
    """His agreed plan on ten shares at 100: a stop at 97, take-profits at 104, 108 and 112."""
    bar = Bar(AT.date(), *(D(100),) * 4, 1)
    tps = (D(104), D(108), D(112))
    return Plan(HELD, bar, D(2), D(swing), D(4), tps, reached, D(0), D(0), D(swing))


class Told:
    """One holding looked at every three minutes; each look is told unless said."""

    def __init__(self, stops: tuple[tuple[str, int], ...] | None = (("97", 10),)) -> None:
        self.seen = Seen(AT, AT.date(), HELD, D(100), None, _plan())
        self.mind: Mind | None = None
        self.stops(stops)

    def stops(self, stops: tuple[tuple[str, int], ...] | None) -> None:
        his = None if stops is None else tuple((D(at), D(n)) for at, n in stops)
        self.seen = replace(self.seen, stops=his)

    def look(self, price: str, delivered: bool = True, **new: object) -> One:
        at = self.seen.at + timedelta(minutes=3)
        self.seen = replace(self.seen, at=at, price=D(price), **new)  # type: ignore[arg-type]
        one = decide(self.seen, self.mind)
        self.mind = one.after(delivered or not one.news)
        return one

    def held(self, shares: int) -> None:
        self.seen = replace(self.seen, held=replace(self.seen.held, shares=D(shares)))


def test_his_stop_nearer_than_one_normal_dip_is_told_too_tight_in_his_message() -> None:
    near = Told((("99.5", 10),)).look("100", dip=D("0.05"))
    assert near.mind.near and "TOO TIGHT" in utter(near) and "5.0%" in utter(near)
    far = Told((("97", 10),)).look("100", dip=D("0.02"))
    assert not far.mind.near and "TOO TIGHT" not in utter(far)


def test_a_price_a_penny_either_side_of_the_agreed_stop_is_one_call_to_sell() -> None:
    t = Told()
    assert t.look("100").order.kind is Kind.NOTHING
    first = t.look("96.90")
    assert first.news and first.order.kind is Kind.ALL
    for price in ("97.05", "96.95", "97.80"):
        again = t.look(price)
        assert again.order.kind is Kind.ALL and not again.news
    back = t.look("98.10")
    assert back.news and back.order.kind is Kind.NOTHING
    assert "BACK OVER ITS STOP £97.00" in back.events[0][1]


def test_a_sale_names_his_stop_to_cancel_first_and_then_each_step_still_missing() -> None:
    t = Told()
    t.look("100")
    half = t.look("107", gap=GAP, dip=D("0.1"))
    assert utter(half) == (
        "SELL HALF: 5 of your 10 shares. Do these one after another, now: 1) cancel your"
        " stop order at £97.00; 2) sell 5 shares, less any you sold since the open; 3) set a new"
        " stop at £99.00 for the 5 shares left"
    )
    t.stops(())  #: half way: the stop is cancelled and nothing is sold
    step = t.look("107")
    assert step.news and "cancel" not in utter(step) and "sell 5 shares" in utter(step)
    t.held(5)  #: sold, and no new stop yet
    last = t.look("107")
    assert last.news and utter(last) == "SET STOP TO £99.00 on all 5 shares"
    t.stops((("99", 5),))
    done = t.look("107")
    assert done.order.kind is Kind.NOTHING and not done.news


def test_a_stop_that_should_be_selling_is_looked_at_before_anything_is_cancelled() -> None:
    t = Told()
    t.look("100")
    words = utter(t.look("96.5"))
    look, cancel, sell = (words.index(x) for x in ("1) look in the app", "cancel your", "sell by"))
    assert look < cancel < sell
    t = Told((("90", 10),))  #: his own lies far below: it is not selling
    t.look("100")
    assert "look in the app" not in utter(t.look("96.5"))


def test_a_stop_of_his_over_the_one_that_counts_is_never_asked_to_come_down() -> None:
    t = Told((("104", 10),))
    one = t.look("106", gap=replace(GAP, day=date(2026, 12, 18)), dip=D("0.1"))
    assert one.mind.stop == D(99) and one.order.kind is Kind.NOTHING and one.mind.near
    half = t.look("120", gap=Gap(AT.date(), D(110), D(118), D(120)))
    assert half.order.level == D(108) and half.order.kind is Kind.HALF
    t = Told((("104", 10),))
    t.look("105", plan="no bars of it are held")
    assert t.look("107", gap=GAP, dip=D("0.1")).order.level == D(104)  #: his own, the higher


def test_a_gap_up_with_no_normal_dip_promises_no_trail_and_keeps_the_agreed_plan() -> None:
    t = Told()
    t.look("100")
    one = t.look("107", gap=GAP, missing=(("dip", "normal dip not known: 3 sessions held"),))
    assert one.order.kind is Kind.HALF and not one.mind.trails
    assert not [w for _, w in one.events if "follows the price up" in w]
    t.held(5)
    t.stops((("99", 5),))
    top = t.look("112.5")
    assert top.order.kind is Kind.ALL  #: its take-profits do still come


def test_a_third_is_asked_for_at_each_of_two_take_profits_and_all_at_the_last() -> None:
    t = Told()
    t.seen = replace(t.seen, held=replace(HELD, shares=D(9)))
    t.look("100")
    one = t.look("104")
    assert (one.order.kind, one.order.shares, one.order.level) == (Kind.THIRD, D(3), D(100))
    assert t.look("103").news is False  #: a price that falls back takes nothing back
    t.held(6)
    t.stops((("100", 6),))
    t.look("104")
    two = t.look("108.2")
    assert (two.order.kind, two.order.shares, two.order.level) == (Kind.THIRD, D(3), D(104))
    t.held(3)
    t.stops((("104", 3),))
    assert t.look("108").order.kind is Kind.NOTHING
    assert t.look("112").order.kind is Kind.ALL and t.look("105.5").order.kind is Kind.ALL


def test_a_level_that_did_not_reach_him_is_told_again_and_never_sells_by_itself() -> None:
    t = Told()
    t.look("100")
    lost = t.look("103", delivered=False, plan=_plan("101"))
    assert lost.order.level == D(101) and t.mind is not None and t.mind.stop == D(97)
    fell = t.look("100.5")  #: under a level he never saw, over the one he has
    assert fell.order.kind is Kind.NOTHING and fell.mind.stop == D(97)
    assert t.look("103").order.level == D(101)


def test_a_touch_that_did_not_reach_him_is_told_late_below_what_is_true_now() -> None:
    t = Told()
    t.look("100")
    t.look("96.5", delivered=False)
    one = t.look("99")
    assert one.news and one.order.kind is Kind.NOTHING
    assert [w.split(":")[0] for _, w in one.events] == ["AT ITS STOP", "BACK OVER ITS STOP £97.00"]
    low = t.look("99", low=(AT + timedelta(minutes=10), D("96.9")))
    assert low.news and "a stop there would have sold" in low.events[0][1]


def test_stops_unread_are_never_called_missing_and_ask_for_nothing_twice() -> None:
    t = Told(None)
    first = t.look("100")
    assert first.order.why == "unread" and "unless yours is there or higher" in utter(first)
    assert not t.look("100").news
    t.stops((("97", 10),))
    assert not t.look("100").news  #: read, and in place
    t.stops(None)
    assert not t.look("100").news
    t.stops(())
    gone = t.look("100")
    assert gone.news and utter(gone) == "SET STOP TO £97.00 on all 10 shares"
    t.stops((("97", 4),))
    assert utter(t.look("100")) == "SET STOP TO £97.00 on 6 of your 10 shares"


def test_a_split_in_doubt_gives_no_instruction_and_forgets_nothing() -> None:
    t = Told()
    t.look("100")
    odd = t.look("160", doubt="the price went to 1.6 times its last")
    assert odd.news and odd.order.kind is Kind.LOOK and "£97.00" in odd.troubles["doubt"]
    assert not t.look("90", doubt="the price went to 1.6 times its last").news
    after = t.look("100", doubt="")
    assert after.news and after.mind.stop == D(97) and "signals are back" in after.events[-1][1]


def test_a_holding_with_no_level_known_says_so_and_no_price_is_cut_down_to_nothing() -> None:
    t = Told(())
    one = t.look("100", plan="not a line the desk keeps prices for")
    assert utter(one) == "LOOK IN THE APP: the desk watches no stop for it"
    assert "NO STOP OF IT IS WATCHED" in one.troubles["plan"] and "bare" in one.troubles
    assert tick(D("0.00001"), "GBP") is None
    assert (shown(D("0.0045"), "GBP"), shown(D("0.00001"), "GBX")) == ("£0.0045", "0.0010p")
    assert shown(D("0.5"), "GBP") == "£0.50"


def test_the_last_take_profit_passed_before_the_desk_followed_it_is_one_fact() -> None:
    t = Told()
    one = t.look("110", plan=_plan(reached=3))
    assert one.order.kind is Kind.SET and one.order.level == D(108)
    passed = "It passed its third take-profit before the desk followed it"
    assert [w for _, w in one.events].count(passed) == 1 and not t.look("110").events


def test_a_split_carries_a_standing_sale_into_the_new_unit() -> None:
    t = Told()
    t.look("100")
    assert t.look("104").order.shares == D(10) / 3
    day = AT.date()
    new = replace(HELD, shares=D(100), cost=D(10))
    tps = (D("10.4"), D("10.8"), D("11.2"))
    plan = Plan(new, _plan().last, D(2), D("9.7"), D("0.4"), tps, 1, D(0), D(0), D("9.7"))
    one = t.look("10.4", held=new, split=day, plan=plan, stops=())
    assert one.news and (one.order.kind, round(one.order.shares, 6)) == (Kind.THIRD, D("33.333333"))


def test_a_sale_that_never_reached_him_is_not_said_to_have_been_asked_for() -> None:
    t = Told()
    t.look("100")
    t.look("104", delivered=False)
    late = t.look("104", day=date(2026, 12, 22))
    assert not [w for _, w in late.events if "asked for" in w]
    assert "did not reach you, and it lapses" in late.events[-1][1]


def test_a_part_asked_for_lapses_with_its_day_and_that_is_said() -> None:
    t = Told()
    t.look("100")
    assert t.look("104").order.kind is Kind.THIRD
    late = t.look("104", day=date(2026, 12, 22))
    assert late.news and late.order.kind is Kind.SET
    assert "was not sold by the close of Mon 21 Dec: that call lapses" in late.events[-1][1]


def test_buying_more_on_a_dip_is_never_answered_by_a_call_to_sell_at_a_level_not_heard() -> None:
    t = Told((("85", 10),))
    t.look("100", plan=_plan("85"))
    more = replace(HELD, shares=D(20), cost=D(94))
    bar = Bar(AT.date(), *(D(88),) * 4, 1)  #: the plan counts a high of 112 from before the buy
    tps = (D(103), D(112), D(121))
    anew = Plan(more, bar, D(2), D(103), D(9), tps, 2, D(0), D(0), D(85))
    one = t.look("88", held=more, plan=anew)
    assert one.order.kind is Kind.SET and one.order.level == D(85)
    low = (AT, D("84.90"))  #: a touch of the stop he had before a buy under it
    under = t.look("80", held=replace(more, shares=D(30), cost=D(89)), low=low)
    assert not [w for _, w in under.events if "fell to" in w]
    assert under.order.kind is Kind.LOOK and under.mind.stop is None
    assert "NO STOP OF IT IS WATCHED" in under.troubles["over"]
    assert not t.look("85.50", low=None).news and t.look("86").order.level == D(85)


def test_after_the_last_take_profit_no_word_says_that_a_call_to_sell_has_ended() -> None:
    t = Told()
    for price in ("100", "96.9", "112", "96.9", "98.5"):  #: from the stop to the last in one look
        one = t.look(price)
        assert (one.order.kind is Kind.ALL) == (price != "100")
        assert not [w for _, w in one.events if "no longer" in w]


def test_a_sale_that_cancels_his_only_stop_always_names_one_to_set_again() -> None:
    t = Told()
    t.look("100", plan="no bars of it are held")
    one = t.look("107", gap=GAP)
    assert one.order.kind is Kind.HALF and one.mind.stop is None
    assert utter(one).endswith("3) set a new stop at £97.00 for the 5 shares left")


def test_two_take_profits_in_one_jump_are_one_order_for_two_thirds() -> None:
    t = Told()
    t.seen = replace(t.seen, held=replace(HELD, shares=D(9)))
    t.look("100")
    both = t.look("108")
    assert (both.order.kind, both.order.shares) == (Kind.TWO, D(6))
    t.held(5)  #: four of the six sold by hand
    rest = t.look("108")
    assert rest.news and (rest.order.kind, rest.order.shares) == (Kind.THIRD, D(2))


def test_a_sale_with_his_stops_unread_and_no_level_known_still_ends_with_a_stop_to_set() -> None:
    t = Told(None)
    t.look("100", plan="no bars of it are held")
    one = t.look("107", gap=GAP)
    assert utter(one).endswith(
        "3) set a new stop yourself for the 5 shares left: the desk knows no level for it"
    )
    t.stops((("97", 10),))
    t.look("107")
    t.stops(None)  #: read once, and then unread: his own last level is not forgotten
    assert "set a new stop at £97.00" in utter(t.look("107"))


def test_his_own_last_level_is_kept_until_what_a_sale_left_is_under_a_stop_again() -> None:
    t = Told()
    t.look("100", plan="no bars of it are held")
    t.look("107", gap=GAP)
    t.stops(())  #: cancelled, and nothing sold
    assert utter(t.look("107")).endswith("2) set a new stop at £97.00 for the 5 shares left")
    t.held(5)
    left = t.look("107")
    assert left.news and utter(left) == "SET STOP TO £97.00 on all 5 shares"
    t.stops((("97", 5),))
    then = t.look("107")
    assert then.news and utter(then) == "LOOK IN THE APP: the desk watches no stop for it"


def test_at_the_very_first_look_nothing_he_may_have_done_that_day_is_asked_for() -> None:
    gap = Told().look("107", gap=GAP, dip=D("0.1"))
    assert gap.order.kind is Kind.SET and "GAP UP" in gap.events[1][1]
    third = Told().look("104.50")
    assert third.order.kind is Kind.SET and third.order.level == D(100)
    assert "It passed its first take-profit before" in third.events[-1][1]


def test_one_look_with_no_plan_is_no_news_and_a_second_is_and_its_return_is_told() -> None:
    t = Told()
    t.look("100")
    assert not t.look("100", plan="its daily bars not read").news
    assert not t.look("100", plan=_plan()).news
    t.look("100", plan="its daily bars not read")
    second = t.look("100")
    assert second.news and "Its stop is still £97.00, and watched" in second.troubles["plan"]
    assert t.look("100", plan=_plan()).events[-1][1] == "Its signals are back"


def test_a_pending_sale_at_a_limit_is_named_only_for_when_the_app_refuses() -> None:
    t = Told((("97", 5),))
    first = t.look("100", limits=((D(120), D(5)),))
    refused = ". If the app refuses, cancel your order to sell at £120.00, then try again"
    assert utter(first) == f"SET STOP TO £97.00 on 5 of your 10 shares{refused}"
    third = utter(t.look("104"))
    assert "1) cancel your stop order at £97.00; 2) sell 3.3333 shares" in third
    assert third.endswith(refused)
    t.stops((("100", 7),))
    t.held(7)
    assert "app refuses" not in utter(t.look("103.50", limits=()))


def test_a_buy_over_the_stop_he_knows_never_takes_it_away() -> None:
    for plan in (_plan(), "its daily bars not read"):
        t = Told((("97", 10),))
        t.look("100")
        more = replace(HELD, shares=D(20), cost=D("98.80"))
        bought = t.look("97.60", held=more, plan=plan)
        assert utter(bought) == "SET STOP TO £97.00 on 10 of your 20 shares"
        assert t.look("96.90").order.kind is Kind.ALL
    t = Told()
    t.look("100")
    t.look("104")  #: a take-profit lifts it to the buy, and no buy lowers it
    after = t.look("103", held=replace(HELD, shares=D(20), cost=D(98)), plan=_plan())
    assert after.mind.stop == D(100)


def test_a_sale_first_asked_for_after_the_close_stands_through_the_next_session() -> None:
    t, next_day = Told(), date(2026, 12, 22)
    t.look("100")
    t.look("104", until=next_day)
    assert t.look("104", day=next_day).order.kind is Kind.THIRD
    assert t.look("104", day=date(2026, 12, 23)).order.kind is Kind.SET


def test_a_lost_first_message_never_brings_back_the_stop_of_a_holding_he_sold() -> None:
    for delivered in (True, False):
        t, day = Told(), date(2026, 12, 23)
        t.look("100")
        assert t.look("96.90").order.kind is Kind.ALL  #: he sells it all, and buys it again later
        t.seen = replace(t.seen, at=AT + timedelta(days=2), day=day, plan=_plan("90"))
        t.stops(())
        held = replace(HELD, cost=D("97.5"), since=day)
        assert t.look("97.50", delivered, held=held).order.level == D(90)
        again = t.look("97.50")
        assert (again.order.kind, again.mind.stop, again.mind.out) == (Kind.SET, D(90), False)


def test_a_split_in_doubt_never_moves_the_price_a_call_to_sell_was_told_at() -> None:
    t = Told()
    t.look("100")
    t.look("96.90")
    assert t.look("160", doubt="a jump").order.kind is Kind.LOOK
    assert t.look("100", doubt="").order.kind is Kind.NOTHING


def test_after_a_buy_under_his_stop_no_high_from_before_it_lifts_the_new_one() -> None:
    t = Told()
    t.look("100")
    t.look("107", gap=replace(GAP, high=D(120)))  #: its normal dip is not known: nothing trails
    more, far = replace(HELD, shares=D(20), cost=D("98.45")), (D(130), D(140), D(150))
    t.look("96.90", held=more, plan=replace(_plan("90"), tps=far))
    t.look("100", dip=D("0.05"))
    assert t.look("116").mind.stop == D(90)


def test_a_part_sale_not_named_while_a_split_is_in_doubt_was_never_told() -> None:
    t = Told()
    t.look("100")
    assert t.look("104", delivered=False).mind.ask is not None
    t.look("104", doubt="a jump")
    assert t.mind is not None and t.mind.ask is not None and not t.mind.ask.told


def test_where_only_the_lift_of_a_stop_is_over_the_price_the_stop_without_it_is_watched() -> None:
    t = Told(())
    t.look("99", plan="its store is locked")
    one = t.look("99", plan=_plan("90", reached=1))  #: lifted to 100, his buy
    assert (one.order.kind, one.order.level, one.troubles) == (Kind.SET, D(90), {})
    assert t.look("89").order.kind is Kind.ALL
    t = Told(())
    t.look("99", plan="its store is locked")
    none = t.look("90.50", plan=_plan("90", reached=1))
    assert none.mind.stop is None and "£90.00 is no use now" in none.troubles["over"]


def test_a_holding_bought_again_and_first_seen_in_doubt_has_nothing_of_the_old_one() -> None:
    for split in (None, date(2026, 12, 22)):
        t, day = Told(()), date(2026, 12, 23)
        t.look("100")
        assert t.look("112").order.kind is Kind.ALL
        t.seen = replace(t.seen, at=AT + timedelta(days=2), day=day, split=split)
        held = replace(HELD, shares=D(5), cost=D(60), since=day)
        odd = t.look("61", held=held, doubt="a jump")
        assert odd.order.kind is Kind.LOOK and "its stop is still" not in odd.troubles["doubt"]
        clear = t.look("61", doubt="", plan=replace(_plan("55"), tps=(D(65), D(70), D(75))))
        assert (clear.order.kind, clear.order.level, clear.order.shares) == (Kind.SET, D(55), D(5))


def test_half_on_a_gap_up_is_of_what_he_held_as_the_day_began_over_a_split_too() -> None:
    for sold, half in ((0, 10), (2, 8), (5, 5)):
        t, day = Told(), date(2026, 12, 22)
        t.look("100")
        t.held(10 - sold)
        t.look("100")
        t.stops(())
        t.seen = replace(t.seen, at=AT + timedelta(days=1), day=day, split=day)
        held, gap = (
            replace(HELD, shares=D(20 - 2 * sold), cost=D(50)),
            Gap(day, D(50), D(53), D(53)),
        )
        one = t.look("53", held=held, gap=gap, plan=replace(_plan("48"), tps=(D(60), D(70), D(80))))
        assert (one.order.kind, one.order.shares) == (Kind.HALF, D(half))


def test_what_did_not_reach_him_is_owed_once_however_often_it_is_tried() -> None:
    t = Told()
    t.look("96.90", delivered=False)
    t.look("96.80", delivered=False)
    words = [w for _, w in t.look("96.70").events]
    assert len([w for w in words if "AT ITS STOP" in w]) == 1
    t.look("100", doubt="a jump")
    t.look("100", doubt="", delivered=False)
    t.look("100", delivered=False)
    assert [w for _, w in t.look("100").events].count("Its signals are back") == 1


def test_a_buy_before_his_day_begins_is_new_once_and_a_risen_stop_waits_for_no_lift() -> None:
    t = Told(())
    t.seen = replace(t.seen, day=date(2026, 12, 18), held=replace(HELD, since=AT.date()))
    assert t.look("100").news and not t.look("100").news
    t.look("101.5", plan=_plan("90", reached=1), day=AT.date())
    t = Told(())
    t.look("99", plan="its store is locked")
    assert t.look("99", plan=_plan("90", reached=1)).mind.stop == D(90)
    assert t.look("99", plan=_plan("95", reached=1)).mind.stop == D(95)  #: the lift is to 100
    assert t.look("102", plan=_plan("95", reached=1)).mind.stop == D(100)


def test_a_new_stop_is_set_only_on_shares_no_old_one_still_covers() -> None:
    t = Told((("90", 5),))
    t.look("100")
    half = t.look("107", gap=GAP, dip=D("0.1"))
    assert utter(half) == (
        "SELL HALF: 5 of your 10 shares. Do these one after another, now: 1) sell 5 shares, less"
        " any you sold since the open; 2) cancel your stop order at £90.00; 3) set a new stop at"
        " £99.00 for the 5 shares left"
    )
    t.stops((("99", 2), ("90", 3)))
    assert "£90.00; 3) set a new stop at £99.00 for the 3 shares no stop then covers" in utter(
        t.look("107")
    )


def test_a_part_sale_looks_first_where_his_own_stop_should_be_selling() -> None:
    for shares, cancel in ((5, ""), (10, "2) if it has not, cancel your stop order at £104.00; ")):
        t = Told((("104", shares),))
        t.look("105", plan="no bars of it are held")
        t.look("107", gap=GAP, dip=D("0.1"))
        words = utter(t.look("103.90"))
        assert "1) look in the app: your own stop at £104.00 may have sold them, or be" in words
        assert cancel in words and "sell by hand what it has not, up to 5 shares" in words
    t = Told((("90", 5), ("97", 5)))
    t.look("100")
    words = utter(t.look("96.50"))
    assert "2) cancel your stop orders still there, of those at £90.00 and £97.00; 3) sell" in words


def test_a_split_of_a_share_that_cost_nothing_breaks_no_look() -> None:
    t = Told(())
    t.look("100", held=replace(HELD, cost=D(0)))
    assert t.look("50", split=AT.date()).order.kind is not Kind.ALL


def test_a_stop_of_his_just_gone_or_unread_is_looked_at_before_the_same_shares_are_sold() -> None:
    for stops in ((), None):
        t = Told((("104", 5),))
        t.look("105", plan="no bars of it are held")
        t.look("107", gap=GAP, dip=D("0.1"))
        t.stops(stops)
        assert "1) look in the app: your own stop at £104.00 may" in utter(t.look("103.90"))
        t.held(5)  #: the sale shows: what is held is known again
        assert "look in the app" not in utter(t.look("103.90"))
        t = Told()
        t.look("100")
        t.stops(stops)
        assert "look in the app: your own" in utter(t.look("96.50"))
    t = Told((("104", 5), ("90", 5)))
    t.look("105", plan="no bars of it are held")
    t.look("107", gap=GAP, dip=D("0.1"))
    assert (
        "2) cancel your stop orders still there, of those at £90.00 and £104.00; 3) sell by hand"
        " what it has not, up to 5 shares, less any you sold since the open; 4) set a new stop at"
        " £99.00 for the 5 shares left"
    ) in utter(t.look("103.90"))


def test_a_stop_of_his_touched_since_is_looked_at_and_no_share_count_is_rounded_up() -> None:
    t = Told((("96.60", 10),))
    t.look("100")
    one = t.look("97.20", low=(AT + timedelta(minutes=5), D("96.50")))
    assert one.order.kind is Kind.ALL and "look in the app: your own stop" in utter(one)
    t = Told(())
    t.seen = replace(t.seen, held=replace(HELD, shares=D("9.33336")))
    assert "9.3333 shares" in utter(t.look("100"))


def test_a_lower_stop_still_there_is_cancelled_whatever_the_one_looked_at_did() -> None:
    t = Told((("97", 5), ("90", 5)))
    t.look("100")
    t.stops((("90", 5),))
    words = utter(t.look("96.50"))
    assert "be selling them now; 2) cancel your stop order at £90.00; 3) sell by hand" in words
    t = Told((("104", 10),))
    t.look("105", plan="no bars of it are held")
    t.look("107", gap=GAP, dip=D("0.1"))
    new = replace(HELD, shares=D(100), cost=D(10))
    t.stops(())
    split = t.look("10.60", split=AT.date(), held=new, gap=None)
    assert split.order.kind is Kind.HALF and "£104.00" not in utter(split)  #: the old unit
    t = Told((("104", 10),))
    t.look("105", plan="no bars of it are held")
    t.look("107", gap=GAP, dip=D("0.1"))
    t.stops(None)
    assert "or where yours was" not in utter(t.look("103.90"))


def test_a_stop_rises_only_to_a_level_one_per_cent_under_the_price() -> None:
    t = Told()
    t.look("100")
    assert t.look("107", gap=GAP, dip=D("0.1")).mind.stop == D(99)
    near = t.look("112", gap=replace(GAP, high=D(112)), dip=D("0.005"))  #: would be 111.44
    assert near.mind.stop == D(99)


def test_the_first_take_profit_lifts_the_stop_to_what_he_paid_even_by_less_than_one_per_cent() -> (
    None
):
    """29 Dec: a fund past its first take-profit kept a stop a hair under what he paid."""
    t = Told((("99.5", 9),))
    t.seen = replace(t.seen, held=replace(HELD, shares=D(9)), plan=_plan("99.5"))
    t.look("102")
    assert t.mind is not None and t.mind.stop == D("99.5")
    t.look("102", plan=_plan("99.9"))
    assert t.mind.stop == D("99.5"), "a small rise from the daily bars alone was told"
    one = t.look("104", plan=_plan("103.5"))  #: the daily stop is too near the price to be used
    assert t.mind.stop == D(100), "past its first take-profit its stop is still under his cost"
    assert (one.order.kind, one.order.shares, one.order.level) == (Kind.THIRD, D(3), D(100))
    t.held(6)
    t.stops((("99.5", 6),))
    left = t.look("104").order
    assert (left.kind, left.shares, left.level) == (Kind.SET, D(6), D(100))
    assert left.cancel == (D("99.5"),), "two stops would stand on the same shares"
    t.stops((("100", 6),))
    assert t.look("104").order.kind is Kind.NOTHING
    locked = t.look("104", plan="its store is locked", stops=((D("99.5"), D(6)),)).order
    assert (locked.kind, locked.level) == (Kind.SET, D(100)), "no plan read, and 99.5 counted"
    t = Told((("99.5", 6),))  #: his own stop leaves the third free, and is still under his cost
    t.seen = replace(t.seen, held=replace(HELD, shares=D(9)), plan=_plan("99.5"))
    t.look("102")
    words = utter(t.look("104"))
    assert "cancel your stop order at £99.50; 3) set a new stop at £100.00 for the 6" in words
