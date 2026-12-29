"""Contract tests for desk.t212_words: a price with no fresh trade is said stale (his 29 Dec)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from desk.t212_dip import Gap
from desk.t212_kept import packed, unpacked
from desk.t212_one import Mind, One, Seen, decide
from desk.t212_seen import Pending
from desk.t212_track import Holding, Plan
from desk.t212_words import HIS_CHOICE, aged, gone, message, row, tables

LINE = Line("TST", "LSE", "GBP", 3)
D = Decimal
TODAY = date(2026, 12, 21)
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def _at(day: date, clock: time, *ohlc: str | Decimal) -> Timed:
    o, h, low, c = (Decimal(x) for x in ohlc)
    return Timed("1m", datetime.combine(day, clock, UTC), o, h, low, c, 100)


def _told(price: str, stops: Pending | None, was: Mind | None = None, **new: object) -> One:
    """One look at ten made-up shares bought at 100, with an agreed stop at 97."""
    held = Holding("X", "TST", D(10), D(100), date(2026, 12, 1), "GBP")
    plan = Plan(held, Bar(TODAY, *(D(100),) * 4, 1), D(2), D(97), D(4), (D(104), D(108), D(112)),
                0, D(0), D(0), D(97))  # fmt: skip
    seen = Seen(AT, TODAY, held, D(price), stops, plan)
    return decide(replace(seen, **new), was)  # type: ignore[arg-type]


def test_the_second_line_is_the_age_in_five_words_and_a_stale_one_heads_the_message() -> None:
    bar = _at(TODAY, time(8, 57), "100", "100", "100", "100")
    assert aged(LINE, [bar], AT) == ("", "Price 3 min old.")
    stale = aged(LINE, [bar], AT + timedelta(minutes=9))
    assert stale == ("STALE: ", "STALE: price 12 min old, last traded Mon 21 Dec 08:57 UK.")
    assert aged(LINE, [bar], AT + timedelta(minutes=2))[0] == ""  #: five minutes old, and fresh
    assert aged(LINE, [bar], AT + timedelta(minutes=2, seconds=1))[0] == "STALE: "
    unknown = "STALE: no trade of it is held, so when it last traded is not known"
    assert aged(None, [], AT) == aged(None, [replace(bar, volume=0)], AT)
    assert aged(None, [], AT) == ("STALE: ", f"{unknown}.")
    assert aged(LINE, [bar], AT + timedelta(hours=12))[1].endswith("; the market is shut.")


def test_a_message_and_the_table_begin_with_the_same_instruction_and_hold_no_other() -> None:
    one = _told("100", ())
    said = message(one, ("", "Price 3 min old.")).split("\n")
    assert said == [
        "T212 TST £100.00: SET STOP TO £97.00 on all 10 shares",
        "Price 3 min old.",
        "Held: 10 shares at £100.00.",
        "Its stop: £97.00, the agreed one, losing £30.00 from the price if it sold all held.",
        "Your own stop: none pending.",
    ]
    table = row(one, ("", "Price 3 min old.")).split("\n  ")
    assert table[:2] == said[:2] and table[-1] == "Next take-profit: £104.00."


def test_a_stale_price_gives_no_action_in_the_message_or_the_table() -> None:
    one = _told("96", ((D(97), D(10)),))  #: fresh, this would call him to sell
    bar = _at(TODAY, time(8, 57), "100", "100", "100", "100")
    age = aged(LINE, [bar], AT + timedelta(days=4))
    assert age[0] == "STALE: "
    want = f"STALE: T212 TST: the price is stale, no instruction\n{age[1]}"
    assert message(one, age) == want
    assert row(one, age) == want.replace("\n", "\n  ")


def test_what_did_not_reach_him_comes_below_what_is_true_now_with_its_own_time() -> None:
    lost = _told("96", ((D(97), D(10)),)).after(delivered=False)
    one = _told("99", ((D(90), D(10)),), lost, at=AT + timedelta(minutes=3))
    said = message(one, ("", "Price 3 min old.")).split("\n")
    assert "SET STOP TO £97.00" in said[0] and "cancel your stop order at £90.00" in said[0]
    assert said[2].startswith("SENT LATE, of Mon 21 Dec 09:00 UK: Held")
    assert said[3].endswith("09:00 UK: AT ITS STOP: £97.00, with the price £96.00.")


def test_a_stop_nearer_than_a_normal_dip_is_a_fact_and_no_advice() -> None:
    one = _told("103.5", ((D(102), D(10)),), dip=D("0.1"), limits=((D(120), D(5)),))
    said = message(one, ("", "Price 3 min old."))
    assert "NOTHING to do" in said and "SET" not in said
    assert "Your own stop: £102.00 on 10 shares; a sale at £120.00 on 5 shares." in said
    assert said.endswith(f"dip of 10.0%: an ordinary dip would reach it. {HIS_CHOICE}")
    assert "at risk" not in said  #: no other level, and no pounds
    alone = _told("100", ((D(97), D(10)),), dip=D("0.1"), plan="no bars").after(delivered=True)
    then = _told("100", ((D(97), D(10)),), alone, dip=D("0.1"))  #: the desk's own level: no choice
    assert then.mind.stop == D(97) and HIS_CHOICE not in message(then, ("", ""))


def test_a_mind_comes_back_whole_from_its_record_and_a_broken_one_is_refused() -> None:
    gap = Gap(TODAY, D(100), D(106), D(110))
    first = _told("100", ((D(97), D(10)),)).after(delivered=True)
    mind = _told("107", ((D(97), D(10)),), first, gap=gap, dip=D("0.1")).after(delivered=False)
    assert mind.ask and mind.owed and unpacked(json.loads(json.dumps(packed(mind)))) == mind
    told = _told("107", None, mind, gap=gap).after(delivered=True)
    assert unpacked(json.loads(json.dumps(packed(told)))) == told
    for field, value in (
        ("out", "yes"),
        ("stop", "x"),
        ("stop", "NaN"),
        ("to", "2026-12-21"),
        ("order", {"kind": "BUY"}),
    ):
        with pytest.raises((KeyError, ValueError, ArithmeticError)):
            unpacked({**packed(told), field: value})


def test_the_table_goes_twice_a_trading_day_four_holdings_to_a_message() -> None:
    looked = [(_told("100", ()), ("", "Price 3 min old."))] * 8
    morning = AT.replace(hour=7, minute=41)
    assert tables(looked, AT.replace(hour=7, minute=39)) == {}
    due = tables(looked, morning)
    assert list(due) == [f"t212 table morning 2026-12-21 {i}" for i in (0, 1)]
    assert [words.count("SET STOP TO £97.00") for words in due.values()] == [4, 4]
    assert all(len(words) < 4096 for words in due.values())
    assert list(tables([], AT.replace(hour=15))) == ["t212 table afternoon 2026-12-21 0"]
    assert tables(looked, morning - timedelta(days=1)) == {}  #: a Sunday
    assert gone("TST", (), AT) == "T212 TST: no longer held."


def test_a_stop_is_nearer_than_a_normal_dip_by_this_looks_own_price_alone() -> None:
    own, dip = ((D(102), D(10)),), D("0.01")
    near = _told("102.50", own, dip=dip)
    assert HIS_CHOICE in row(near, ("", ""))
    was = near.after(delivered=True)
    assert "nearer" not in row(_told("103.90", own, was, dip=dip), ("", ""))  #: 1.8% under it now
    assert "nearer" not in row(_told("102.50", None, was, dip=dip), ("", ""))  #: unread: not known
    far = _told("103.90", own, dip=dip).after(delivered=True)
    assert HIS_CHOICE in row(_told("102.50", own, far, dip=dip), ("", ""))
    alone = replace(near.seen, plan="no bars of it are held")
    look = decide(alone, None)
    assert "LOOK IN" in row(look, ("", "")) and HIS_CHOICE in row(look, ("", ""))
    sale = _told("112.50", ((D(110), D(10)),), was, dip=D("0.05"))
    assert "SELL ALL" in row(sale, ("", "")) and HIS_CHOICE not in row(sale, ("", ""))


def test_a_price_carried_since_the_last_trade_says_when_that_was() -> None:
    def bar(minutes: int, volume: int) -> Timed:
        return Timed("1m", AT - timedelta(minutes=minutes), *(D(100),) * 4, volume)

    assert aged(None, [bar(5, 5), bar(3, 0)], AT) == (
        "",
        "Price 3 min old, last traded Mon 21 Dec 08:55 UK.",
    )
    assert aged(None, [bar(90, 5), bar(3, 5)], AT)[1] == "Price 3 min old."
    assert aged(None, [bar(-1, 5)], AT)[1] == "Price 0 min old."


def _plan(one: One) -> Plan:
    assert isinstance(one.seen.plan, Plan)
    return one.seen.plan


def test_the_stop_that_counts_is_told_with_the_pounds_it_would_lose_from_the_price() -> None:
    far = (D(120), D(130), D(140))  # no take-profit reached: the stop stays at 97
    for price, lose in (("100", "£30.00"), ("110", "£130.00")):
        base = _told(price, ())
        one = _told(price, (), plan=replace(_plan(base), tps=far))
        for said in (message(one, ("", "")), row(one, ("", ""))):
            stop = next(line for line in said.split("\n") if "Its stop: £97.00" in line)
            assert lose in stop, stop
    pence = _told("100", (), held=replace(_told("100", ()).seen.held, unit="GBX"))
    assert "Its stop: 9,700.00p, the agreed one, losing £30.00" in message(pence, ("", ""))
