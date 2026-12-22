"""Contract tests for desk.t212_guide: a fund's normal dip from its own one-minute bars, a gap up
sold by half and trailed under the high, a stop too tight and a holding with none (his 21 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.t212_guide import Guide, Memory, Stops, guide, normal_dip, said, whole
from desk.t212_track import Holding

LINE = Line("TST", "LSE", "GBP", 3, isin="IE00BK5BR626")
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


def test_the_normal_dip_is_the_80th_percentile_of_twenty_whole_sessions_else_unknown() -> None:
    seen = _gapped()
    assert normal_dip(LINE, whole(LINE, seen), TODAY) == (Decimal("0.16"), 20)
    holed = [b for b in seen if b.start.date() != BEFORE[3] or b.start.hour < 16]
    share, count = normal_dip(LINE, whole(LINE, holed), TODAY)
    assert count == 19 and share == Decimal("0.17")  #: one that broke off is no session
    few = [b for b in seen if b.start.date() > BEFORE[10]]
    with pytest.raises(ValueError, match="9 sessions held, 10 needed"):
        normal_dip(LINE, whole(LINE, few), TODAY)
    short = _guide("100", [b for b in _sessions() if b.start.date() > BEFORE[5]], _stop("97"))
    assert short.sessions == 14 and "(of 14 sessions)" in " ".join(said(short).values())


def test_a_gap_up_says_sell_half_and_trail_the_rest_under_the_high_by_the_funds_own_measured_dip() -> (  # noqa: E501 - the check is named by the card
    None
):
    before = _guide("100", _sessions(), at=AT.replace(hour=7))
    now = _guide(was=before.memory)
    words = said(now)[f"{LINE.isin} gap 2026-12-21"]
    assert "opened £106.00, 6.0% over its last close £100.00" in words
    assert words.endswith("SELL HALF now, 5.0000 of 10.0000 sh, and a stop on the rest at £92.40")
    assert _guide(seen=_gapped("104.9")).gap is None  #: under 5% is no gap up
    assert _guide(held=replace(HELD, since=TODAY)).gap is None  #: bought after it opened
    sold = _guide(was=now.memory, held=replace(HELD, shares=Decimal(5)))
    assert sold.sell == 0 and sold.memory.told == Decimal("92.40")  #: never half of the half
    assert "less any you have already sold" in said(_guide())[f"{LINE.isin} gap 2026-12-21"]


def test_the_trail_only_rises_and_is_told_again_at_each_one_per_cent() -> None:
    first = _guide(stops=_stop("80"))
    assert first.aim == first.memory.told == Decimal("92.40")
    lower = _guide("100", _gapped(high="106"), _stop("80"), first.memory)
    assert lower.memory.told == first.memory.told  #: a lower high never lowers the stop
    little = _guide("108", _gapped(high="110.5"), _stop("92.4"), first.memory)
    assert little.memory.told == first.memory.told
    raised = _guide("112", _gapped(high="115"), _stop("92.4"), first.memory)
    assert raised.aim == raised.memory.told == Decimal("96.60")
    hit = _guide("92", stops=_stop("80"), was=first.memory)
    assert list(said(hit)) == [f"{LINE.isin} trail hit"] and hit.aim is None
    assert "at or under its trailing stop £92.40: sell the rest" in " ".join(said(hit).values())


def test_a_stop_nearer_than_one_normal_dip_is_too_tight_and_no_stop_is_unprotected() -> None:
    calm = _sessions()
    tight = _guide("100", calm, _stop("96.5"))
    words = said(tight)[f"{LINE.isin} tight 96.5"]
    assert "TOO TIGHT" in words and "3.5% under the price" in words and "£84.00" in words
    assert "£125 more at risk" in words  #: ten shares, 96.50 to 84.00
    pence = said(_guide("100", calm, _stop("96.5"), held=replace(HELD, unit="GBX")))
    told = pence[f"{LINE.isin} tight 96.5"]  #: the same pounds, its levels alone told in pence
    assert "your stop 9,650.00p" in told and "8,400.00p, £125 more at risk" in told
    wide = _guide("100", calm, _stop("84"))
    assert not wide.tight and said(wide) == {}
    assert not _guide("90", calm, _stop("84"), wide.memory).tight  #: the price fell to it, no fault
    bare = said(_guide("100", calm))
    assert bare == {
        f"{LINE.isin} unprotected": "T212 UNPROTECTED: TST £100.00: no pending stop;"
        " set one at £70.00"
    }
    assert "on 6.0000 of its 10.0000 sh" in " ".join(
        said(_guide("100", calm, _stop("80", 4))).values()
    )
    assert said(_guide("100", calm, None)) == {}  #: stops unread: never said to be missing


def test_a_split_or_a_price_in_another_unit_is_never_a_gap_up() -> None:
    assert _guide("1060", _gapped("1060", "1060")).gap is None  #: ten for one, by its jump
    split = replace(LINE, splits=frozenset({(TODAY, Decimal(2))}))
    got = guide(HELD, Decimal(200), split, _gapped("200", "200"), Stops(), None, None, AT)
    assert got.gap is None and got.dip is None and "0 sessions" in got.missing[0]
    odd = _guide("10600")
    assert odd.gap is None and "another unit" in odd.missing[0] and odd.bare == 10


def test_bars_unread_keep_the_trail_and_the_gaps_own_shares() -> None:
    first = _guide(stops=_stop("92.4"))
    lost = _guide(seen=(), was=first.memory, stops=None)
    assert lost.memory == first.memory and lost.sell == 5  #: half is still to go


def test_the_trail_outlives_the_bars_that_showed_its_gap_and_a_split_ends_it() -> None:
    first = _guide(stops=_stop("80"))
    broke = [*_gapped(), _at(date(2026, 12, 22), time(8), "100", "100", "100", "100")]
    later = _guide("92", broke, _stop("80"), first.memory, at=AT + timedelta(days=1))
    assert later.gap is None and later.hit and not later.tight  #: the gap's day broke off at once
    assert _guide("9.2", stops=_stop("8"), was=first.memory).memory.told == 0  #: ten to one
    assert _guide("1000", stops=_stop("8"), was=first.memory).memory.told == 0  #: one for ten
    dipped = guide(
        HELD, Decimal(102), LINE, _gapped(), _stop("92.4"), Decimal(103), first.memory, AT
    )
    assert not dipped.hit and not dipped.memory.half  #: the plan's lifted stop is not his now
    calmer = [replace(b, low=max(b.low, Decimal(99))) for b in _gapped()]
    assert _guide("100", calmer, was=first.memory).memory.told == first.memory.told  #: no new high
    creep = _guide("108", _gapped(high="110.9"), _stop("92.4"), first.memory).memory
    assert not _guide("92.6", _gapped(high="110.9"), _stop("92.4"), creep).hit  #: as told, 92.40


def test_half_is_asked_for_once_a_gap_whatever_he_buys_back_or_the_price_does() -> None:
    first = _guide()
    sold = _guide(was=first.memory, held=replace(HELD, shares=Decimal(5)))
    assert _guide(was=sold.memory, held=replace(HELD, shares=Decimal(7))).sell == 0
    hit = _guide("92", was=first.memory)
    assert hit.hit and _guide("100", was=hit.memory).sell == 0


def test_a_stop_set_where_he_was_told_is_never_then_too_tight() -> None:
    calm = _sessions()
    none = guide(HELD, Decimal(100), LINE, calm, Stops(), None, None, AT)
    assert none.aim == 84
    kept = guide(HELD, Decimal(99), LINE, calm, _stop("84"), None, none.memory, AT)
    assert not kept.tight
    assert guide(HELD, Decimal(99), LINE, calm, _stop("90"), None, kept.memory, AT).tight
