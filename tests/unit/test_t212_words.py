"""Contract tests for desk.t212_words: each guidance in the words he reads, one sale at a time, and
a late price said late, first (his 21 and 22 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from desk.t212_guide import Guide, Memory, Stops, guide
from desk.t212_track import Holding
from desk.t212_track import plan as plan_of
from desk.t212_words import SELL_ALL, dated, row, said, sells, told_to_do

LINE = Line("TST", "LSE", "GBP", 3, isin="GB00BH4HKS39")
TODAY = date(2026, 12, 21)
BEFORE = venues.sessions("LSE", date(2026, 11, 23), date(2026, 12, 18))  #: twenty sessions
HELD = Holding(LINE.isin or "", "TST", Decimal(10), Decimal(90), date(2026, 12, 1), "GBP")
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def _at(day: date, clock: time, *ohlc: str | Decimal) -> Timed:
    o, h, low, c = (Decimal(x) for x in ohlc)
    return Timed("1m", datetime.combine(day, clock, UTC), o, h, low, c, 100)


def test_a_price_over_five_minutes_old_is_late_and_one_with_no_time_is_not_known() -> None:
    bar = _at(TODAY, time(8, 55), "100", "100", "100", "100")
    head, line = dated(LINE, [bar], "GBP", AT)
    assert head == "" and "£100.00 at Mon 21 Dec 08:55 UK, 5 min old." in line
    head, line = dated(LINE, [bar], "GBP", AT + timedelta(seconds=1))
    assert head == "LATE by 6 min, " and line.endswith("6 min old: LATE.")
    assert dated(LINE, [], "GBP", AT)[0] == "PRICE AGE NOT KNOWN, "
    assert "market is shut" in dated(LINE, [bar], "GBP", AT + timedelta(hours=12))[1]
    carried = replace(bar, start=bar.start + timedelta(minutes=4), volume=0)
    assert "last traded Mon 21 Dec 08:55" in dated(LINE, [bar, carried], "GBP", AT)[1]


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


def _days() -> list[Bar]:
    """Daily bars about 100 to today, the desk's own, for a plan."""
    first, dear = TODAY - timedelta(days=59), Decimal(100)
    return [Bar(first + timedelta(days=i), dear, dear + 1, dear - 1, dear, 1000) for i in range(60)]


def _said(g: Guide, kind: str) -> str:
    return said(g)[f"{LINE.isin} {kind}"]


def test_a_raised_trail_and_a_hit_one_are_told_with_their_levels() -> None:
    first = _guide(stops=_stop("80"))
    assert "raise yours from £80.00 to £92.40" in _said(first, "level 92.40 own 80")
    raised = _guide("112", _gapped(high="115"), _stop("92.4"), first.memory)
    assert "its stop is £96.60, trailing" in _said(raised, "level 96.60 own 92.4")
    hit = _guide("92", stops=_stop("80"), was=first.memory)
    assert "trailing stop £92.40: SELL all 10 shares now, by hand" in _said(hit, "trail hit")
    assert sells(hit, "no plan") in SELL_ALL and sells(first, "no plan") == "gap"
    own = _guide("92", stops=_stop("92.4"), was=first.memory)
    assert "your own stop at £92.40 should be selling all 10 shares" in _said(own, "trail hit")


def test_a_tight_stop_is_told_in_the_same_pounds_for_a_line_quoted_in_pence() -> None:
    calm = _gapped("100", "100")
    tight = _guide("100", calm, _stop("96.5"))
    words = said(tight)[f"{LINE.isin} tight 96.5"]
    assert "TOO TIGHT" in words and "3.5% under the price" in words and "£70.00" in words
    assert "£265 more at risk" in words  #: ten shares, 96.50 to the 70.00 that counts
    pence = said(_guide("100", calm, _stop("96.5"), held=replace(HELD, unit="GBX")))
    told = pence[f"{LINE.isin} tight 96.5"]  #: the same pounds, its levels alone told in pence
    assert "your stop 9,650.00p" in told and "7,000.00p, £265 more at risk" in told
    wide = _guide("100", calm, _stop("84"))
    assert not wide.tight and "nothing to do" in _said(wide, "level 70")
    assert not _guide("90", calm, _stop("84"), wide.memory).tight  #: the price fell to it, no fault
    bare = _said(_guide("100", calm), "unprotected")
    assert bare.endswith("you have no pending stop: set one at £70.00")
    part = _said(_guide("100", calm, _stop("80", 4)), "unprotected")
    assert "no pending stop on 6 of its 10 shares" in part
    unread = said(_guide("100", calm, None))  #: stops unread: never said to be missing
    assert list(unread) == [f"{LINE.isin} level 70"] and "cannot be read" in _said(
        _guide("100", calm, None), "level 70"
    )


def test_a_doubt_and_a_low_missed_ask_him_to_look_and_name_no_trade() -> None:
    odd = _guide("200", _gapped("200", "200"), _stop("80"))
    words = _said(odd, "doubt")
    assert "a gap up or a share split" in words and "no instruction" in words
    assert words.endswith("If it was no split, its stop is still £70.00")
    assert sells(odd, "no plan") == "" and set(said(odd)) == {
        f"{LINE.isin} doubt",
    }
    first = _guide(stops=_stop("80"))
    dip = _at(TODAY, time(9, 7), "95", "95", "91", "95")
    got = _guide("108", [*_gapped(), dip], _stop("80"), first.memory, at=AT.replace(minute=20))
    words = _said(got, "crossed 92.40")
    assert "fell to £91.00 at Mon 21 Dec 09:07 UK" in words and "£92.40" in words


def test_a_dip_measured_on_few_sessions_says_how_many() -> None:
    short = _guide("100", [b for b in _sessions() if b.start.date() > BEFORE[5]], _stop("97"))
    assert "(of 14 sessions)" in " ".join(said(short).values())


def test_the_tables_row_gives_one_instruction_and_never_hold_when_the_stops_were_not_read() -> None:
    calm, plan = _sessions(), "TST: no plan"
    got = {
        name: row(g, plan, "age").split("\n")[0]
        for name, g in {
            "sell": _guide(),
            "none": _guide("100", calm),
            "unread": _guide("100", calm, None),
            "tight": _guide("100", calm, _stop("96.5")),
            "raise": _guide("100", calm, _stop("60")),
            "hold": _guide("100", calm, _stop("70")),
        }.items()
    }
    assert got["sell"].startswith("TST: SELL HALF now, 5 of your 10 shares")
    assert got["none"].startswith("TST: NO STOP")
    assert "it cannot be read, and should be £70.00" in got["unread"]
    assert got["tight"].startswith("TST: STOP TOO TIGHT: an ordinary dip would sell it")
    assert got["raise"] == "TST: RAISE STOP TO £70.00"
    blind = guide(HELD, Decimal(100), LINE, calm, _stop("84"), None, None, AT)
    assert told_to_do(blind, plan).startswith("NO STOP OF ITS IS WATCHED")  #: never HOLD
    made = plan_of(LINE, replace(HELD, cost=Decimal(100)), _days())
    assert told_to_do(_guide("100", calm, _stop("70")), made) == "HOLD"
    full = row(_guide("100", calm, _stop("70")), plan, "age")
    assert "Yours £70.00, 30.0% or £300 under the price" in full and "Normal dip 16.0%" in full
    part = row(_guide("100", calm, _stop("70", 4)), plan, "age")
    assert "£120 under the price, on 4 of 10 shares" in part
    odd = _guide("200", _gapped("200", "200"), _stop("80"))
    assert told_to_do(odd, plan).startswith("NOT SURE")
    assert "Next target none while in doubt" in row(odd, plan, "age")
