"""Contract tests for desk.t212_guide: a fund's normal dip from its own one-minute bars, a gap up
sold by half and trailed under the high, a stop too tight and a holding with none (his 21 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.t212_guide import Guide, Memory, Stops, guide
from desk.t212_track import Holding
from desk.t212_words import said

LINE = Line("TST", "LSE", "GBP", 3, isin="GB00BH4HKS39")
TODAY = date(2026, 12, 21)
BEFORE = venues.sessions("LSE", date(2026, 11, 23), date(2026, 12, 18))  #: twenty sessions
HELD = Holding(LINE.isin or "", "TST", Decimal(10), Decimal(90), date(2026, 12, 1), "GBP")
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


def _guide(
    price: str = "108",
    seen: Sequence[Timed] | None = None,
    stops: Stops | None = Stops(),  # noqa: B008 - frozen
    was: Memory | None = None,
    held: Holding = HELD,
    at: datetime = AT,
) -> Guide:
    bars = _gapped() if seen is None else seen
    return guide(held, Decimal(price), LINE, bars, stops, Decimal(70), was, at)


def _stop(level: str, shares: int = 10) -> Stops:
    return Stops(Decimal(level), Decimal(shares))


def test_after_a_gap_up_half_is_to_go_and_the_rest_trails_one_normal_dip_under_the_high() -> None:
    before = _guide("100", _sessions(), at=AT.replace(hour=7))
    now = _guide(was=before.memory)
    assert now.sell == 5 and now.memory.sure and now.aim == Decimal("92.40")
    assert _guide(seen=_gapped("104.9")).gap is None  #: under 5% is no gap up
    assert _guide(held=replace(HELD, since=TODAY)).gap is None  #: bought after it opened
    sold = _guide(was=now.memory, held=replace(HELD, shares=Decimal(5)))
    assert sold.sell == 0 and sold.memory.told == Decimal("92.40")  #: never half of the half
    assert not _guide().memory.sure  #: first seen after the open: a sale may have been missed


def test_the_trail_only_rises_and_by_one_per_cent_or_more_at_a_time() -> None:
    first = _guide(stops=_stop("80"))
    assert first.low and first.counts == Decimal("92.40")
    lower = _guide("100", _gapped(high="106"), _stop("80"), first.memory)
    assert lower.memory.told == first.memory.told  #: a lower high never lowers the stop
    little = _guide("108", _gapped(high="110.5"), _stop("92.4"), first.memory)
    assert little.memory.told == first.memory.told and not little.low
    raised = _guide("112", _gapped(high="115"), _stop("92.4"), first.memory)
    assert raised.low and raised.counts == Decimal("96.60")
    hit = _guide("92", stops=_stop("80"), was=first.memory)
    assert hit.hit and hit.aim is None


def test_a_stop_nearer_than_one_normal_dip_is_too_tight_and_no_stop_is_unprotected() -> None:
    calm = _sessions()
    tight = _guide("100", calm, _stop("96.5"))
    assert tight.tight and tight.memory.fair == 84
    wide = _guide("100", calm, _stop("84"))
    assert not wide.tight and not wide.bare
    assert not _guide("90", calm, _stop("84"), wide.memory).tight  #: the price fell to it, no fault
    bare = _guide("100", calm)
    assert bare.bare == 10 and bare.aim == 70
    assert _guide("100", calm, _stop("80", 4)).bare == 6
    assert _guide("100", calm, None).bare == 0  #: stops unread: never said to be missing


def test_a_jump_that_may_be_a_split_is_never_a_gap_up_and_gives_no_instruction() -> None:
    for seen, price in ((_gapped("200", "200"), "200"), (_gapped("1000", "1000"), "1000")):
        odd = _guide(price, seen, _stop("80"))  #: two for one, ten for one: nothing recorded
        assert odd.gap is None and odd.doubt and not odd.sell and odd.aim is None
        assert not odd.tight and not odd.low
        assert "a gap up or a share split" in odd.doubt
        assert _guide(price, (), _stop("80"), odd.memory).doubt  #: bars unread: still in doubt
    day = date(2026, 12, 22)  #: a gap up the day after is no instruction either, still in doubt
    seen = [*_gapped("200", "200"), _at(TODAY, time(16, 29), "200", "200", "200", "200")]
    seen.append(_at(day, time(8), "212", "212", "212", "212"))
    after = _guide("212", seen, at=AT + timedelta(days=1))
    assert after.doubt and after.gap is None and not after.sell
    early = _guide("200", _sessions())  #: the price jumped, its bars not yet in
    assert early.doubt and early.bare == 10
    known = replace(LINE, splits=frozenset({(TODAY, Decimal(2))}))
    got = guide(HELD, Decimal(200), known, _gapped("200", "200"), Stops(), None, None, AT)
    assert got.gap is None and not got.doubt and "0 sessions" in got.missing[0]
    real = replace(LINE, real_moves=frozenset({(TODAY, Decimal(200))}))
    assert guide(HELD, Decimal(200), real, _gapped("200", "200"), Stops(), None, None, AT).sell == 5
    assert not _guide("100", _gapped("200", "200"), held=replace(HELD, since=TODAY)).memory.gap


def test_a_split_trading_212_has_made_in_his_account_is_seen_by_its_shares_and_cost() -> None:
    before = _guide("100", _sessions(), at=AT.replace(hour=7)).memory
    five_for_four = replace(HELD, shares=Decimal(8), cost=Decimal("112.5"))
    got = _guide("125", _gapped("125", "125"), was=before, held=five_for_four)
    assert got.doubt and got.gap is None and not got.sell
    early = _guide(
        "106", was=_guide("108").memory, held=replace(HELD, shares=Decimal(20), cost=Decimal(45))
    )
    assert early.doubt  #: his account shows two for one before the price does
    assert not _guide("53", was=early.memory, held=early.held).hit
    for shares, cost, since in (("9", "100", TODAY), ("9.2", "97.83", HELD.since)):
        anew = replace(HELD, shares=Decimal(shares), cost=Decimal(cost), since=since)
        got = _guide("100", _sessions(), was=before, held=anew)
        assert not got.doubt  #: the same pounds bought anew, or part sold and part bought
    sold = _guide("125", _gapped("125", "125"), was=before, held=replace(HELD, shares=Decimal(8)))
    assert not sold.doubt and sold.gap is not None  #: a sale leaves the cost as it was


def test_a_new_gap_after_a_trail_hit_he_let_pass_sells_half_under_its_own_high() -> None:
    hit = _guide("92", was=_guide().memory)
    assert hit.hit
    day = date(2026, 12, 22)
    seen = [*_gapped(), _at(TODAY, time(16, 29), "91", "91", "91", "91")]
    seen.append(_at(day, time(8), "97", "101", "97", "97"))
    new = _guide("100", seen, was=hit.memory, at=AT + timedelta(days=1))
    assert new.sell == 5 and not new.hit
    assert new.memory.told == Decimal("83.83")  #: 17% under 101, this gap's own high, not 110


def test_a_low_between_two_looks_that_crossed_the_trail_is_found_with_its_time() -> None:
    first = _guide(stops=_stop("80"))  #: at 09:00 the trail is told: 92.40
    dip = _at(TODAY, time(9, 7), "95", "95", "91", "95")
    got = _guide("108", [*_gapped(), dip], _stop("80"), first.memory, at=AT.replace(minute=20))
    assert got.crossed == (dip, Decimal("92.40"))
    early = _at(TODAY, time(8, 59), "95", "95", "91", "95")  #: before he was told the level
    assert _guide("108", [*_gapped(), early], _stop("80"), first.memory).crossed is None
    late = [*_gapped(high="116"), dip]  #: the low arrives after the trail was raised past it
    raised = _guide("112", _gapped(high="116"), _stop("80"), first.memory, at=AT.replace(minute=9))
    assert raised.memory.told == Decimal("97.44")
    then = _guide("112", late, _stop("80"), raised.memory, at=AT.replace(minute=20))
    assert then.crossed == (dip, Decimal("92.40"))
    hit = _guide("92", stops=_stop("80"), was=first.memory).memory
    low = _at(TODAY, time(9, 7), "92", "92", "92", "92")
    assert _guide("108", [*_gapped(), low], _stop("80"), hit).crossed is None  #: told as a hit


def test_bars_unread_keep_the_trail_and_the_gaps_own_shares() -> None:
    first = _guide(stops=_stop("92.4"))
    lost = _guide(seen=(), was=first.memory, stops=None)
    assert lost.memory == first.memory and lost.sell == 5  #: half is still to go


def test_the_trail_outlives_the_bars_that_showed_its_gap_and_a_split_ends_it() -> None:
    first = _guide(stops=_stop("80"))
    broke = [*_gapped(), _at(date(2026, 12, 22), time(8), "100", "100", "100", "100")]
    later = _guide("92", broke, _stop("80"), first.memory, at=AT + timedelta(days=1))
    assert later.gap is None and later.hit and not later.tight  #: the gap's day broke off at once
    assert _guide("9.2", stops=_stop("8"), was=first.memory).hit is False  #: ten to one: in doubt
    turned = replace(LINE, splits=frozenset({(date(2026, 12, 22), Decimal("0.1"))}))
    day = _at(date(2026, 12, 22), time(8), "9.2", "9.2", "9.2", "9.2")
    next_day = AT + timedelta(days=1)
    split = guide(
        HELD, Decimal("9.2"), turned, [*_gapped(), day], _stop("8"), None, first.memory, next_day
    ).memory
    assert split.told == 0 and split.fair < 10 and not split.doubt  #: no level of the old unit
    assert _guide("1000", stops=_stop("8"), was=first.memory).aim is None  #: one for ten
    dipped = guide(
        HELD, Decimal(102), LINE, _gapped(), _stop("92.4"), Decimal(103), first.memory, AT
    )
    assert not dipped.hit and not dipped.memory.half  #: the plan's lifted stop is not his now
    calmer = [replace(b, low=max(b.low, Decimal(99))) for b in _gapped()]
    assert _guide("100", calmer, was=first.memory).memory.told == first.memory.told  #: no new high
    creep = _guide("108", _gapped(high="110.9"), _stop("92.4"), first.memory).memory
    assert not _guide("92.6", _gapped(high="110.9"), _stop("92.4"), creep).hit  #: as told, 92.40


def test_a_gap_up_not_known_never_hides_the_dip_or_the_other_way_round() -> None:
    holed = [b for b in _gapped() if b.start.date() != BEFORE[-1]]
    got = _guide(seen=holed, stops=_stop("107"))
    assert got.tight and "gap up not known" in got.missing[0]
    few = [b for b in _gapped() if b.start.date() > BEFORE[12]]
    assert _guide(seen=few).sell == 5 and "dip not known" in _guide(seen=few).missing[0]


def test_one_bar_far_off_both_its_neighbours_moves_no_trail_and_crosses_none() -> None:
    first = _guide(stops=_stop("80")).memory
    after = _at(TODAY, time(9, 9), "110", "110", "110", "110")
    for wild in ("11000", "1.1"):
        bad = _at(TODAY, time(9, 7), wild, wild, wild, wild)
        clean, odd = (
            _guide(
                "112", [*_gapped(high="115"), *more], _stop("80"), first, at=AT.replace(minute=20)
            )
            for more in ([after], [bad, after])
        )
        assert odd == clean and odd.low and odd.counts == Decimal("96.60") and odd.crossed is None


def test_a_day_with_no_bar_yet_is_told_only_once_trading_has_run_half_an_hour() -> None:
    for clock, told in ((time(7), False), (time(8, 20), False), (time(8, 31), True)):
        got = _guide("100", _sessions(), at=datetime.combine(TODAY, clock, UTC))
        assert any("gap up not known" in why for why in got.missing) is told


def test_a_split_in_his_account_is_in_doubt_with_no_bars_read() -> None:
    halved = replace(HELD, shares=Decimal(20), cost=Decimal(45))
    got = _guide("53", (), _stop("80"), _guide().memory, held=halved)
    assert "your account" in got.doubt and not got.hit and got.aim is None


def test_a_doubt_mutes_the_trail_and_does_not_forget_it() -> None:
    first = _guide(stops=_stop("80"))
    odd = _guide("160", stops=_stop("80"), was=first.memory, at=AT.replace(minute=3))
    assert odd.doubt and not odd.hit and odd.aim is None and odd.crossed is None
    after = _guide("91", stops=_stop("80"), was=odd.memory, at=AT.replace(minute=6))
    assert not after.doubt and after.hit and not after.tight  #: 92.40 stands as he was told it


def test_half_is_asked_for_once_a_gap_whatever_he_buys_back_or_the_price_does() -> None:
    first = _guide()
    sold = _guide(was=first.memory, held=replace(HELD, shares=Decimal(5)))
    assert _guide(was=sold.memory, held=replace(HELD, shares=Decimal(7))).sell == 0
    hit = _guide("92", was=first.memory)
    assert hit.hit and _guide("100", was=hit.memory).sell == 0


def test_a_trail_is_only_ever_hit_at_a_level_he_was_told() -> None:
    first = _guide(stops=_stop("80"))  #: told 92.40
    late = _guide("95", _gapped(high="116"), _stop("92.4"), first.memory)  #: 97.44, over the price
    assert not late.hit and late.memory.told == Decimal("92.40")
    again = _guide("99", _gapped(high="116"), _stop("92.4"), late.memory)
    assert again.low and again.counts == Decimal("97.44")  #: told once the price is over it
    unheard = _guide("92")
    assert not unheard.hit and not unheard.memory.told


def test_buying_more_after_the_trail_was_hit_ends_it() -> None:
    hit = _guide("92", was=_guide().memory)
    more = replace(HELD, shares=Decimal(30))
    fresh = _guide(
        "92",
        [*_gapped(), _at(date(2026, 12, 22), time(8), "92", "92", "92", "92")],
        was=hit.memory,
        held=more,
        at=AT + timedelta(days=1),
    )
    assert not fresh.hit and fresh.aim == 70


def test_a_stop_set_where_he_was_told_is_never_then_too_tight() -> None:
    calm = _sessions()
    none = guide(HELD, Decimal(100), LINE, calm, Stops(), None, None, AT)
    assert none.aim == 84
    kept = guide(HELD, Decimal(99), LINE, calm, _stop("84"), None, none.memory, AT)
    assert not kept.tight
    assert guide(HELD, Decimal(99), LINE, calm, _stop("90"), None, kept.memory, AT).tight


def test_a_gap_up_says_sell_half_and_trail_the_rest_under_the_high_by_the_funds_own_measured_dip() -> (  # noqa: E501 - the check is named by the card
    None
):
    before = _guide("100", _sessions(), at=AT.replace(hour=7))
    now = _guide(was=before.memory)
    words = said(now)[f"{LINE.isin} gap 2026-12-21"]
    assert "opened £106.00, 6.0% over its last close £100.00" in words
    assert "SELL HALF now, 5 of your 10 shares. Then set the stop on the rest at £92.40" in words
    assert _guide(seen=_gapped("104.9")).gap is None  #: under 5% is no gap up
    assert _guide(held=replace(HELD, since=TODAY)).gap is None  #: bought after it opened
    sold = _guide(was=now.memory, held=replace(HELD, shares=Decimal(5)))
    assert sold.sell == 0 and sold.memory.told == Decimal("92.40")  #: never half of the half
    assert "less any you have already sold" in said(_guide())[f"{LINE.isin} gap 2026-12-21"]
