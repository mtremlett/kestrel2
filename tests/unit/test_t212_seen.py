"""Contract tests for desk.t212_seen: a holding's state measured from its one-minute bars and his
account, and what desk.t212_one makes of it. Every holding and price here is made up."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from desk.t212_one import Kind, Mind, One, decide
from desk.t212_seen import Pending, seen, session
from desk.t212_track import Holding, Plan

D = Decimal
TODAY = date(2026, 12, 21)
BEFORE = venues.sessions("LSE", TODAY - timedelta(days=28), TODAY - timedelta(days=1))
LINE = Line("TST", "LSE", "GBP", 1)
HELD = Holding("X", "TST", Decimal(10), Decimal(90), date(2026, 12, 1), "GBP")
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def _at(day: date, clock: time, *ohlc: str | Decimal) -> Timed:
    o, h, low, c = (Decimal(x) for x in ohlc)
    return Timed("1m", datetime.combine(day, clock, UTC), o, h, low, c, 100)


def _sessions(days: Sequence[date] = BEFORE) -> list[Timed]:
    """Sessions of three bars about 100 whose dips are 1%, 2% ... 20%, out of order."""
    out = []
    for i, day in enumerate(days):
        low = Decimal(100 - (i * 7 % 20 + 1))
        out += [
            _at(day, time(8), "100", "100", "99", "100"),
            _at(day, time(11), "100", "100", low, "100"),
            _at(day, time(16, 29), "100", "100", "100", "100"),
        ]
    return out


def _gapped(opened: str = "106", high: str = "110") -> list[Timed]:
    return [*_sessions(), _at(TODAY, time(8), opened, high, opened, opened)]


def _look(
    price: str = "108",
    bars: Sequence[Timed] | None = None,
    was: Mind | None = None,
    held: Holding = HELD,
    minutes: int = 0,
    line: Line | None = LINE,
    stops: Pending | None = (),
) -> One:
    """One look with no agreed plan, so that every level comes from the bars."""
    at, got = AT + timedelta(minutes=minutes), _gapped() if bars is None else bars
    return decide(seen(held, Decimal(price), line, got, stops, "no plan", was, at), was)


def _gap_day() -> One:
    """A look before the open, and then the one that sees the gap up."""
    return _look(was=_look("100", _sessions(), minutes=-70).after(delivered=True))


def test_a_gap_up_is_measured_and_half_is_to_go_with_the_rest_a_normal_dip_under_the_high() -> None:
    one = _gap_day()
    assert one.seen.dip == Decimal("0.16")  #: the 16th of 20 falls
    assert one.seen.gap and (one.seen.gap.open, one.seen.gap.high) == (D(106), D(110))
    assert (one.order.kind, one.order.shares, one.order.level) == (
        Kind.HALF,
        D(5),
        Decimal("92.40"),
    )


def test_a_jump_that_may_be_a_split_is_a_doubt_and_gives_no_instruction() -> None:
    for price in ("160", "31", "50"):
        one = _look(price, _sessions())
        assert one.order.kind is Kind.LOOK and "share split" in one.seen.doubt, price
    jumped = _look("160", _sessions()).after(delivered=True)
    unread = _look("160", (), jumped, minutes=3)
    assert jumped.doubt and unread.seen.doubt == jumped.doubt  #: no bars read: a jump still stands


def test_a_split_in_his_account_is_seen_by_its_shares_and_cost_and_a_trade_is_not_one() -> None:
    was = _gap_day().after(delivered=True)
    assert was.stop == Decimal("92.40")
    for shares, cost, split in ((100, 9, TODAY), (5, 90, None), (20, 95, None), (1, 900, TODAY)):
        held = replace(HELD, shares=Decimal(shares), cost=Decimal(cost))
        got = _look("108", was=was, held=held, minutes=3)
        assert got.seen.split == split, shares
        assert (got.order.kind is Kind.LOOK) == (split is not None)
    known = replace(LINE, splits=frozenset({(TODAY, Decimal(10))}))
    told = replace(was, day=BEFORE[-1], split=BEFORE[-1])  #: his account showed it days before
    assert _look("108", was=told, minutes=3, line=known).seen.split == BEFORE[-1]
    before = replace(was, day=BEFORE[-1])
    after = _look("10.8", was=before, held=replace(HELD, shares=Decimal(100), cost=Decimal(9)),
                  line=known, bars=())  # fmt: skip
    assert after.seen.split == TODAY and not after.seen.doubt
    #: The half still stands, and its trail goes on, both in the new unit.
    assert (after.order.kind, after.order.shares) == (Kind.HALF, D(50))
    assert after.mind.stop == D("9.24")


def test_a_low_between_two_looks_at_the_stop_he_was_told_is_found_with_its_time() -> None:
    was = _look().after(delivered=True)
    low = _at(TODAY, time(9, 1), "107", "107", "92", "107")
    one = _look("107", [*_gapped(), low], was, minutes=3)
    assert one.seen.low == (low.start, D(92))
    assert one.news and any("a stop there would have sold" in w for _, w in one.events)
    again = _look("107", [*_gapped(), low], one.after(delivered=True), minutes=6)
    assert again.seen.low is None and not again.news
    early = _at(TODAY, time(8, 59), "107", "107", "92", "107")
    assert _look("107", [*_gapped(), early], was, minutes=3).seen.low is None  #: before he knew


def test_a_dip_once_measured_keeps_the_trail_when_the_bars_are_unread() -> None:
    was = _look().after(delivered=True)
    one = _look("120", (), was, minutes=3)
    assert one.mind.trails and one.mind.stop == Decimal("100.80")  #: 120 less 16%
    assert "dip" not in one.troubles and one.seen.missing[0][0] == "dip"


@pytest.mark.parametrize(("minutes", "told"), [(-40, False), (0, True)])
def test_a_day_with_no_bars_is_named_only_after_half_an_hour_of_trading(
    minutes: int, told: bool
) -> None:
    one = _look("100", _sessions(), minutes=minutes)
    assert ("gap" in one.troubles) == told
    assert "dip" in _look("100", _sessions(BEFORE[-4:])).troubles
    assert "not a line" in _look("100", line=None).troubles["dip"]


def test_his_day_begins_at_0740_uk_and_a_weekend_is_its_friday() -> None:
    assert session(datetime(2026, 12, 21, 7, 39, tzinfo=UTC)) == date(2026, 12, 18)
    assert session(datetime(2026, 12, 21, 7, 41, tzinfo=UTC)) == TODAY
    assert session(datetime(2026, 12, 20, 12, 0, tzinfo=UTC)) == date(2026, 12, 18)


def test_one_bad_print_is_no_split_no_gap_and_no_touch_of_his_stop() -> None:
    odd = _at(TODAY, time(8, 30), "0.5", "0.5", "0.5", "0.5")
    after = _at(TODAY, time(8, 31), "106", "106", "106", "106")
    one = _look(bars=[*_gapped(), odd, after])
    assert one.order == _look().order and not one.seen.doubt


def test_a_sale_asked_for_after_the_close_may_be_made_in_the_next_session() -> None:
    assert _look(minutes=0).seen.until == TODAY
    assert _look(minutes=9 * 60).seen.until == TODAY + timedelta(days=1)


def test_a_recorded_split_his_account_does_not_show_yet_is_a_doubt_and_then_the_split() -> None:
    next_day, asked = 24 * 60, _look(was=_look("100", _sessions(), minutes=-70).mind, minutes=480)
    was = asked.after(delivered=True)  #: a half asked for after the close stands on the next day
    for times in (D(10), D("0.1")):
        line = replace(LINE, splits=frozenset({(TODAY + timedelta(days=1), times)}))
        early = _look("108", was=was, minutes=next_day - 70, line=line)
        assert early.order.kind is Kind.LOOK and "does not show it yet" in early.seen.doubt
        new = replace(HELD, shares=10 * times, cost=90 / times)
        mind = early.after(delivered=True)
        one = _look(str(D(108) / times), was=mind, held=new, minutes=next_day - 40, line=line)
        assert (one.order.kind, one.order.shares) == (Kind.HALF, 5 * times)
        assert one.mind.trails and one.mind.stop == D("92.4") / times
    line = replace(LINE, splits=frozenset({(TODAY, D(10))}))
    late = _look("108", was=replace(was, day=BEFORE[-1]), minutes=6 * next_day, line=line)
    assert "does not show it yet" not in late.seen.doubt and late.seen.split == TODAY


def test_a_recorded_split_first_seen_in_his_account_days_later_is_no_lasting_doubt() -> None:
    day = date(2026, 12, 14)
    line, new = replace(LINE, splits=frozenset({(day, D(10))})), (D(100), D(9))
    old = replace(_look("100", _sessions()).mind, day=date(2026, 12, 11))
    bars = [
        b if b.start.date() < day else _at(b.start.date(), b.start.time(), "10", "10", "9.9", "10")
        for b in _sessions()
    ]
    held = replace(HELD, shares=new[0], cost=new[1])
    one = _look("10", bars, old, held, line=line)
    assert one.seen.split == day and not one.seen.doubt


def test_a_share_that_cost_nothing_and_a_price_halved_with_no_bars_stop_no_look() -> None:
    free = replace(HELD, cost=D(0))
    was = _look("100", _sessions(), held=free).mind
    assert not _look("100", _sessions(), was, free, minutes=3).seen.doubt
    line = replace(LINE, splits=frozenset({(TODAY - timedelta(days=7), D(2))}))
    before = replace(was, day=date(2026, 12, 11))
    assert _look("100", _sessions(), before, free, line=line).order.kind is not Kind.ALL
    told = _gap_day().after(delivered=True)  #: its stop: 92.40
    odd = _look("10.8", (), told, minutes=3)
    assert odd.order.kind is Kind.LOOK and "no bars" in odd.seen.doubt
    assert _look("80", (), told, minutes=3).order.kind is Kind.ALL


def test_a_doubt_that_needs_no_bars_ends_without_them() -> None:
    told = replace(_gap_day().after(delivered=True), ask=None)  #: its stop: 92.40
    odd = _look("49", (), told, minutes=3).after(delivered=True)
    assert odd.doubt and not _look("100", (), odd, minutes=6).seen.doubt
    assert _look("85", (), odd, minutes=9).order.kind is Kind.ALL
    fell = _look("85", (), told, minutes=3).after(delivered=True)
    assert _look("49", (), fell, minutes=6).order.kind is Kind.ALL  #: a call made already stands
    line, day = replace(LINE, splits=frozenset({(TODAY + timedelta(days=1), D(10))})), 24 * 60
    waits = _look("108", (), told, minutes=day - 70, line=line).after(delivered=True)
    new = replace(HELD, shares=D(100), cost=D(9))
    one = _look("10.8", (), waits, new, minutes=day - 40, line=line)
    assert waits.doubt and not one.seen.doubt and one.seen.split == TODAY + timedelta(days=1)


def test_a_split_shown_in_his_account_and_recorded_later_ends_its_doubt_without_bars() -> None:
    told = replace(_gap_day().after(delivered=True), ask=None, gap=None)
    new = replace(HELD, shares=D(20), cost=D(45))
    odd = _look("54", (), told, new, minutes=3).after(delivered=True)
    assert "shows in your account" in odd.doubt
    line = replace(LINE, splits=frozenset({(TODAY, D(2))}))
    assert not _look("54", (), odd, new, minutes=24 * 60, line=line).seen.doubt


def test_with_no_bars_a_price_far_from_its_last_daily_close_is_a_doubt() -> None:
    last = Bar(BEFORE[-1], *(D(100),) * 4, 1)
    tps = (D(110), D(120), D(130))
    plan = Plan(HELD, last, D(2), D(90), D(10), tps, 0, D(0), D(0), D(90))

    def at(price: str, was: Mind | None) -> One:
        return decide(seen(HELD, D(price), LINE, (), (), plan, was, AT), was)

    told = at("100", None).after(delivered=True)
    for was in (None, told):
        assert [at(price, was).order.kind for price in ("50", "1000", "10")] == [Kind.LOOK] * 3
    assert at("85", told).order.kind is Kind.ALL
    fell = at("85", told).after(delivered=True)
    assert at("50", fell).order.kind is Kind.ALL
    assert at("850", fell).order.kind is Kind.LOOK  #: up from it, it is no fall going on
    assert not at("100", at("50", told).after(delivered=True)).seen.doubt
