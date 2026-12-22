"""Contract tests for desk.t212_dip: a fund's normal dip and its gaps up from its own one-minute
bars, and a jump that may be a share split never read as a gap (his 21 and 22 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.t212_dip import Gap, gap_up, normal_dip, one_unit, whole
from desk.t212_track import APART

LINE = Line("TST", "LSE", "GBP", 3, isin="GB00BH4HKS39")
TODAY = date(2026, 12, 21)
SINCE = date(2026, 12, 1)
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
BEFORE = venues.sessions("LSE", date(2026, 11, 23), date(2026, 12, 18))  #: twenty sessions


def _at(day: date, clock: time, *ohlc: str | Decimal) -> Timed:
    o, h, low, c = (Decimal(x) for x in ohlc)
    return Timed("1m", datetime.combine(day, clock, UTC), o, h, low, c, 100)


def _seen(opened: str = "106", high: str = "110") -> list[Timed]:
    """Sessions about 100 whose dips are 1%, 2% ... 20%, out of order, then today's first bar."""
    out = []
    for i, day in enumerate(BEFORE):
        low = Decimal(100 - (i * 7 % 20 + 1))
        out += [
            _at(day, time(8), "100", "100", "99", "100"),
            _at(day, time(11), "100", "100", low, "100"),
            _at(day, time(16, 29), "100", "100", "100", "100"),
        ]
    return [*out, _at(TODAY, time(8), opened, high, opened, opened)]


def _doubt(line: Line, seen: Sequence[Timed], price: str, split: date | None = None) -> str:
    return one_unit(line, seen, Decimal(price), SINCE, split, AT)[1]


def test_the_normal_dip_is_the_80th_percentile_and_a_day_that_broke_off_is_not_counted() -> None:
    days = whole(LINE, _seen(), TODAY)
    assert normal_dip(LINE, days, TODAY) == (Decimal("0.16"), 20)
    holed = [b for b in _seen() if b.start.date() != BEFORE[-1] or b.start.hour < 16]
    assert normal_dip(LINE, whole(LINE, holed, TODAY), TODAY)[1] == 19
    yesterday = [b for b in holed if b.start.date() < TODAY]  #: the newest, yet broken off
    assert normal_dip(LINE, whole(LINE, yesterday, TODAY), TODAY)[1] == 19
    few = [b for b in _seen() if b.start.date() > BEFORE[10]]
    with pytest.raises(ValueError, match="9 sessions held, 10 needed"):
        normal_dip(LINE, whole(LINE, few, TODAY), TODAY)


def test_a_gap_up_is_an_open_five_per_cent_over_the_last_close_while_he_held() -> None:
    def gaps(seen: Sequence[Timed], since: date = SINCE) -> tuple[Gap | None, date | None]:
        return gap_up(LINE, whole(LINE, seen, TODAY), since, TODAY)

    bought = BEFORE[5]  #: every session since is held beside the one before it
    assert gaps(_seen(), bought) == (Gap(TODAY, Decimal(100), Decimal(106), Decimal(110)), None)
    assert gaps(_seen("105"), bought)[0] is not None  #: 5% itself is one
    assert gaps(_seen("104.9"), bought) == (None, None)
    assert gaps(_seen(), TODAY) == (None, None)  #: bought that day


def test_a_session_with_none_held_before_it_is_named_and_never_read_as_no_gap() -> None:
    def gaps(seen: Sequence[Timed]) -> tuple[Gap | None, date | None]:
        return gap_up(LINE, whole(LINE, seen, TODAY), BEFORE[5], TODAY)

    assert gaps([b for b in _seen() if b.start.date() == TODAY]) == (None, TODAY)
    apart = [b for b in _seen() if b.start.date() != BEFORE[-1]]
    assert gaps(apart) == (None, TODAY)
    stale = [b for b in _seen() if b.start.date() <= BEFORE[-4]]  #: the bars stop days ago
    assert gaps(stale) == (None, TODAY) and gaps([]) == (None, TODAY)
    broke = [b for b in stale if b.start.date() != BEFORE[-4] or b.start.hour < 16]
    assert gap_up(LINE, whole(LINE, broke, BEFORE[-4]), BEFORE[5], BEFORE[-4])[1] is None
    dropped = whole(LINE, broke, date(2026, 12, 19))  #: a Saturday: Wednesday to Friday are due
    assert gap_up(LINE, dropped, BEFORE[5], date(2026, 12, 19)) == (None, BEFORE[-1])
    leap = BEFORE[-5]  #: a gap up both sides of which are held, then a session missing
    raised = [
        replace(b, open=b.open + 10, high=b.high + 10, low=b.low + 10, close=b.close + 10)
        if b.start.date() >= leap
        else b
        for b in _seen("100")
        if b.start.date() != BEFORE[-3]
    ]
    found, unknown = gaps(raised)
    assert found is not None and found.day == leap and unknown == BEFORE[-2]


def test_a_jump_that_may_be_a_split_is_in_doubt_until_the_line_records_it() -> None:
    assert _doubt(LINE, _seen(), "108") == ""
    assert "a gap up or a share split" in _doubt(LINE, _seen("150", "150"), "150")
    assert _doubt(LINE, _seen("149", "149"), "149") == ""  #: under half as much again: a gap up
    third = str(Decimal(100) / APART)
    assert "a crash" in _doubt(LINE, _seen(third, third), third)
    assert _doubt(LINE, _seen("40", "40"), "40") == ""  #: a fall short of a third keeps its stop
    assert "a crash or a share split" in _doubt(LINE, _seen("50", "50"), "50")  #: but a half
    within = [*_seen("100"), _at(TODAY, time(8, 30), "50", "50", "50", "50")]
    assert _doubt(LINE, within, "50") == ""  #: no split comes within a session: his stop stands
    assert "a gap up or a share split" in _doubt(LINE, _seen(), "212")  #: the bars not yet in
    assert "a crash or a share split" in _doubt(LINE, _seen("10", "10"), "10")
    assert "your account" in _doubt(LINE, _seen(), "108", split=TODAY)
    split = replace(LINE, splits=frozenset({(TODAY, Decimal(2))}))
    kept, doubt = one_unit(split, _seen("200", "200"), Decimal(200), SINCE, None, AT)
    assert doubt == "" and len(kept) == 1  #: known: the bars before it are in the old unit
    real = replace(LINE, real_moves=frozenset({(TODAY, Decimal(200))}))
    kept, doubt = one_unit(real, _seen("200", "200"), Decimal(200), SINCE, None, AT)
    assert doubt == "" and len(kept) == 61


def test_a_break_is_excused_by_its_own_record_alone() -> None:
    def line(*days: date) -> Line:
        return replace(LINE, splits=frozenset((day, Decimal(2)) for day in days))

    friday = BEFORE[-1]  #: its bars are missing, and the split is recorded on it
    holed = [b for b in _seen("200", "200") if b.start.date() != friday]
    assert _doubt(line(friday), holed, "200") == ""
    announced = line(date(2027, 1, 11))  #: entered ahead of its day: it explains nothing now
    assert "a gap up or a share split" in _doubt(announced, _seen("200", "200"), "200")
    older = line(BEFORE[10])
    assert "a gap up or a share split" in _doubt(older, _seen("200", "200"), "200")
    #: Trading 212 changed his account a day after the recorded one: the same split
    assert _doubt(line(friday), _seen(), "108", split=TODAY) == ""


def test_a_doubt_ends_when_his_account_has_shown_no_split_for_some_days() -> None:
    seen = _seen("155", "155")
    for days, doubted in ((0, True), (5, True), (6, False)):
        kept, doubt = one_unit(LINE, seen, Decimal(155), SINCE, None, AT + timedelta(days=days))
        assert bool(doubt) is doubted
        assert len(kept) == (1 if doubted else 61)  #: a real move: the bars before it count again
    later = AT + timedelta(days=6)
    assert one_unit(LINE, seen, Decimal(155), SINCE, TODAY, later)[1]  #: his account showed one
    kept, doubt = one_unit(LINE, _seen("1000", "1000"), Decimal(1000), SINCE, None, later)
    assert doubt == "" and len(kept) == 61  #: his account settles it, whatever its size


def test_a_split_in_his_account_stays_in_doubt_beside_the_record_of_another() -> None:
    other = replace(LINE, splits=frozenset({(TODAY, Decimal(2))}))
    assert "your account" in _doubt(other, _seen("200", "200"), "200", split=BEFORE[-6])


def test_a_split_in_his_account_is_a_doubt_however_short_the_bars() -> None:
    late = [b for b in _seen("100") if b.start.date() == TODAY]
    for seen in ([], late):
        for split in (BEFORE[-2], TODAY):
            assert "your account" in _doubt(LINE, seen, "100", split=split)
    assert _doubt(LINE, late, "100", split=date(2026, 11, 27)) == ""  #: before he bought
    ahead = replace(LINE, splits=frozenset({(date(2026, 12, 23), Decimal(2))}))
    assert "your account" in _doubt(ahead, _seen(), "108", split=TODAY)  #: not yet its day


def test_a_recorded_split_does_not_settle_a_jump_before_it() -> None:
    known = replace(LINE, splits=frozenset({(TODAY, Decimal(2))}))
    jumped = [
        replace(b, open=b.open * 2, high=b.high * 2, low=b.low * 2, close=b.close * 2)
        if b.start.date() == BEFORE[-1]
        else b
        for b in _seen("400", "400")
    ]
    assert f"on {BEFORE[-1]}" in _doubt(known, jumped, "400")


def test_a_jump_from_before_he_bought_is_no_doubt_of_his() -> None:
    seen = _seen("200", "200")
    kept, doubt = one_unit(LINE, seen, Decimal(200), TODAY, None, AT)
    assert doubt == "" and len(kept) == 1
    assert one_unit(LINE, seen, Decimal(400), TODAY, None, AT)[1]  #: the price since: his
