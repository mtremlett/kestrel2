"""RB-1147: a take-profit is reached by a named price at a named moment, or not at all."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from test_t212_one import AT, HELD, D, Told

from desk.lines import POLLED_LINES
from desk.store import Bar
from desk.t212_kept import packed, unpacked
from desk.t212_one import Ask, Kind, clock
from desk.t212_track import plan


def test_a_third_is_asked_only_on_a_named_price_that_reached_the_take_profit() -> None:
    """The first take-profit is at 104; the kept count of an old look has no price behind it."""
    old = Told()
    old.look("100")
    assert old.mind is not None
    bare = Ask(Kind.THIRD, D(20) / 3, D(10), AT.date(), True)
    kept = packed(replace(old.mind, taken=1, base=D(10), ask=bare))
    kept.pop("hit", None)  #: as every count was kept before
    old.mind = unpacked(kept)
    now = old.look("101")
    assert now.order.kind is not Kind.THIRD, "a third is asked on a count with no price behind it"
    assert old.mind is not None and not old.mind.taken
    assert "no price" in " ".join(text for _, text in now.events)

    #: the third take-profit too: all was to go, and no ask stands beside it
    kept = packed(replace(old.mind, taken=3, ended=True, base=D(10), ask=None))
    kept.pop("hit")
    old.mind = unpacked(kept)
    now = old.look("101")
    assert now.order.kind is not Kind.ALL and not old.mind.ended
    assert "no price" in " ".join(text for _, text in now.events), "withdrawn unsaid"

    #: all was to go, and only the first is proved: its third is still due, unless sold
    for base, due in ((D(10), Kind.THIRD), (D(15), Kind.SET)):
        kept = packed(replace(old.mind, taken=3, ended=True, base=base, ask=None))
        kept.pop("hit")
        old.mind = unpacked(kept)
        now = old.look("104.60")
        words = " ".join(text for _, text in now.events)
        assert now.order.kind is due, words
        assert ("104.60" in words) == (due is Kind.THIRD), words

    #: he sold on the false count: that is said to be put right, and the third never asked again
    for taken, left in ((1, D(20) / 3), (2, D(10) / 3)):
        sold = Told()
        sold.look("100")
        sold.seen = replace(sold.seen, held=replace(HELD, shares=left))
        sold.look("100")
        assert sold.mind is not None
        kept = packed(replace(sold.mind, taken=taken, base=D(10), ask=None))
        kept.pop("hit", None)
        sold.mind = unpacked(kept)
        words = " ".join(text for _, text in sold.look("101").events)
        assert "no price" in words, f"withdrawn unsaid: {words}"
        now = sold.look("104.60")
        assert now.order.kind not in (Kind.THIRD, Kind.TWO, Kind.ALL), "sold twice"

    #: two thirds cut to what is proved: it is a third, and lapses in that name
    for taken, shares, price in ((2, D(10), "104.60"), (3, D(20) / 3, "108.60")):
        cut = Told()
        cut.look("100")
        cut.seen = replace(cut.seen, held=replace(HELD, shares=shares))
        cut.look("100")
        assert cut.mind is not None
        two = None if taken == 3 else Ask(Kind.TWO, D(10) / 3, D(10), AT.date(), True)
        kept = packed(replace(cut.mind, taken=taken, ended=taken == 3, base=D(10), ask=two))
        kept.pop("hit", None)
        cut.mind = unpacked(kept)
        assert cut.look(price).order.kind is Kind.THIRD
        later = cut.look("101", day=date(2026, 12, 30))
        words = " ".join(text for _, text in later.events)
        assert "The third asked for" in words, words

    told = Told()
    told.look("100")
    hit = told.look("104.60")
    words = " ".join(text for _, text in hit.events)
    assert hit.order.kind is Kind.THIRD
    assert "104.60" in words, f"the price that reached it is not named: {words}"
    assert clock(told.seen.at) in words, f"its moment is not named: {words}"
    assert told.look("102").order.kind is Kind.THIRD, "one truly reached stands"
    assert told.mind is not None and unpacked(packed(told.mind)) == told.mind


def test_a_daily_bar_after_the_buy_day_names_its_high_and_day() -> None:
    days = [date(2026, 11, n) for n in range(10, 31)] + [HELD.since, date(2026, 12, 2)]
    bars = [Bar(d, D(100), D(101), D(99), D(100), 1) for d in days]
    bars[-1] = replace(bars[-1], high=D(105))
    line = Told()
    line.look("100")
    made = plan(POLLED_LINES[0], HELD, bars)
    words = " ".join(text for _, text in line.look("101", plan=made).events)
    assert made.hits == ((D(105), date(2026, 12, 2)),) * 3
    assert "£105.00" in words and "Wed 02 Dec" in words, words
