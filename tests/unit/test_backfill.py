"""A missing daily bar filled from the broker, else the archive, once; else named."""

from __future__ import annotations

import csv
from contextlib import closing
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest

from desk import backfill, bars, history, keeper, paper, venues
from desk.bars import Source
from desk.lines import LINES, POUND, STUDIED, Line
from desk.store import Answer, Bar, Refused

SPY = next(line for line in LINES if line.symbol == "SPY")
ISF = next(line for line in LINES if line.symbol == "ISF")
FRIDAY, LOST = date(2026, 11, 13), date(2025, 10, 24)
TODAY = date(2026, 11, 17)


def bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price + 1, price - 1, price, 1000)


def test_the_broker_first_the_archive_for_the_rest_a_second_run_nothing(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path) as held:
        held.days(SPY, [bar(date(2026, 11, 12), "600")])
        held.days(ISF, [bar(date(2025, 10, 23), "10")])
    asked: list[str] = []

    def broker(_line: object, day: date) -> list[Bar] | Refused:
        asked.append("b")
        return [bar(FRIDAY, "601")] if day == FRIDAY else Refused("the broker's 200: no data")

    def archived(_line: object, day: date) -> list[Bar] | Refused:
        asked.append("a")
        return [bar(LOST, "10")] if day == LOST else Refused("empty")

    wanted = [(SPY, FRIDAY), (ISF, LOST)]
    wrote, named = backfill.fill(path, wanted, backfill.ordered(broker, archived), TODAY)
    assert wrote == [f"SPY {FRIDAY}: IBKR paper", f"ISF {LOST}: archive, backfilled"] and not named
    assert bars.sources(path, SPY, bars.DAILY)[Source.IBKR] == 1
    assert [b.day for b in bars.daily(path, ISF)] == [date(2025, 10, 23), LOST]
    asked.clear()
    assert (
        backfill.fill(path, wanted, backfill.ordered(broker, archived), TODAY) == ([], [])
        and not asked
    )


def test_a_planted_missing_traded_day_is_filled_and_a_named_holiday_stays_empty(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    missing, labor_day = date(2022, 9, 28), date(2022, 9, 5)
    with bars.writing(path) as held:
        held.days(SPY, [bar(date(2022, 9, 27), "390")])
    asks = backfill.ordered(lambda _l, d: [bar(d, "391")], lambda *_: pytest.fail("asked"))
    wrote, named = backfill.fill(path, [(SPY, labor_day), (SPY, missing)], asks, TODAY)
    assert wrote == [f"SPY {missing}: IBKR paper"] and not named
    assert [b.day for b in bars.daily(path, SPY)] == [date(2022, 9, 27), missing]


def test_a_day_neither_source_gives_is_named_and_never_filled(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path) as held:
        held.days(ISF, [bar(date(2025, 10, 23), "10")])
    nothing = Refused("no bar")
    wrote, named = backfill.fill(
        path, [(ISF, LOST)], backfill.ordered(lambda *_: nothing, lambda *_: []), TODAY
    )
    assert wrote == [] and len(named) == 1 and "no source gives it" in named[0]
    assert "no bar" in named[0] and "gave no bar" in named[0]
    assert [b.day for b in bars.daily(path, ISF)] == [date(2025, 10, 23)]


def test_a_hole_among_years_of_bars_is_judged_beside_both_sides_as_of_today(tmp_path: Path) -> None:
    path = tmp_path / bars.LIVE
    days = [
        d for d in venues.sessions(ISF.venue, date(2022, 1, 3), date(2026, 11, 16)) if d != LOST
    ]
    with bars.writing(path) as held:
        held.days(ISF, [bar(d, str(10 + d.day % 3)) for d in days])
    refusal = backfill.fill(
        path, [(ISF, LOST)], backfill.ordered(lambda *_: [bar(LOST, "1100")], lambda *_: []), TODAY
    )
    assert not refusal[0] and "out of line" in refusal[1][0]
    wrote, named = backfill.fill(
        path, [(ISF, LOST)], backfill.ordered(lambda *_: [bar(LOST, "11")], lambda *_: []), TODAY
    )
    assert wrote == [f"ISF {LOST}: IBKR paper"] and not named
    assert [b.day for b in bars.daily(path, ISF)] == sorted([*days, LOST])


def test_a_settled_day_the_store_judged_unfit_for_every_source_is_kept_answered_and_not_asked_again(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    days = [
        d for d in venues.sessions(ISF.venue, date(2022, 1, 3), date(2026, 11, 16)) if d != LOST
    ]
    with bars.writing(path) as held:
        held.days(ISF, [bar(d, str(10 + d.day % 3)) for d in days])
    unfit = backfill.ordered(lambda *_: [bar(LOST, "1100")], lambda *_: [bar(LOST, "1200")])
    busy = backfill.ordered(lambda *_: [bar(LOST, "1100")], lambda *_: Refused("busy"))
    backfill.fill(path, [(ISF, LOST)], busy, TODAY)
    assert backfill.answered(path, [s for s, _ in busy], TODAY) == {}, "a refusal never counts"
    backfill.fill(path, [(ISF, LOST)], unfit, TODAY)
    kept = backfill.answered(path, [s for s, _ in unfit], TODAY)
    assert list(kept) == [(ISF.symbol, LOST)]


def test_the_pounds_gaps_are_filled_from_the_fed_and_a_day_it_lacks_is_named(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path) as held:
        held.days(POUND, [bar(date(2020, 1, 6), "1")])
    table = "d,r\n2020-01-07,1.31\n2020-01-08,\n2020-01-09,1.32\n"
    wrote, named = backfill.fill_pound(path, table, date(2020, 1, 10))
    assert wrote == ["2020-01-07: 1.31", "2020-01-09: 1.32"] and named == ["2020-01-08"]
    assert bars.sources(path, POUND, bars.DAILY)[Source.FED_NOON] == 2
    assert backfill.fill_pound(path, table, date(2020, 1, 10))[0] == []


def test_the_backfill_keeps_no_second_name_for_the_unit_rule() -> None:
    assert not hasattr(backfill, "in_currency")
    pence = Bar(FRIDAY, Decimal("7791"), Decimal("7823"), Decimal("7626"), Decimal("7716"), 9)
    pounds = Bar(FRIDAY, Decimal("77.91"), Decimal("78.23"), Decimal("76.26"), Decimal("77.16"), 9)
    assert history.in_currency([pence], 100) == [pounds]
    assert history.in_currency([pounds], 1) == [pounds]
    assert history.in_currency(Refused("no data"), 100) == Refused("no data")


def _refused_then_filled(tmp: Path, monkeypatch: pytest.MonkeyPatch, cannot: Exception) -> None:
    """The broker that cannot be asked refuses that line and day; the next source fills it."""
    doors: list[paper.Door] = []

    def start(_wire: object, _send: object, door: paper.Door) -> int:
        doors.append(door)
        raise cannot

    monkeypatch.setattr(paper, "dial", lambda talk: talk(BytesIO(), lambda _b: None))
    monkeypatch.setattr(paper, "start", start)
    refused = backfill._broker(tmp, datetime(2026, 11, 17, 12, tzinfo=UTC))
    first, second = LINES[0], LINES[1]

    def broker(line: Line, day: date) -> Answer:
        return [bar(LOST, "10")] if line == second else refused(line, day)

    asks = backfill.ordered(broker, lambda *_: [bar(LOST, "10")])
    wrote, named = backfill.fill(tmp / bars.LIVE, [(first, LOST), (second, LOST)], asks, TODAY)
    assert wrote == [
        f"{first.symbol} {LOST}: {Source.BACKFILL.value}",
        f"{second.symbol} {LOST}: {Source.IBKR.value}",
    ]
    assert not named
    refusal = refused(first, LOST)
    assert isinstance(refusal, Refused)
    assert first.symbol in refusal.reason and str(LOST) in refusal.reason
    assert str(cannot) in refusal.reason
    assert set(doors) == {paper.Door(history.CLIENT)}


def test_a_silent_gateway_refuses_that_line_and_day_and_the_next_source_fills_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _refused_then_filled(tmp_path, monkeypatch, TimeoutError("timed out"))


@pytest.mark.parametrize("cannot", [ConnectionRefusedError("no gateway"), history.Busy("a round")])
def test_a_closed_gateway_or_a_desk_round_refuses_the_broker_and_the_next_source_fills_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cannot: Exception
) -> None:
    _refused_then_filled(tmp_path, monkeypatch, cannot)


def test_a_day_the_broker_lacks_is_taken_from_local_stooq_before_the_archive(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    with bars.writing(path) as held:
        held.days(ISF, [bar(date(2025, 10, 23), "10")])
    asks = backfill.ordered(
        lambda *_: Refused("no data"),
        lambda *_: pytest.fail("archive asked"),
        lambda *_: [bar(LOST, "10")],
    )
    wrote, named = backfill.fill(path, [(ISF, LOST)], asks, TODAY)
    assert wrote == [f"ISF {LOST}: old desk: stooq_store daily rows"] and not named


def test_the_pound_command_fills_from_the_fed_and_exits_1_on_a_named_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / keeper.HOT
    with bars.writing(path) as held:
        held.days(POUND, [bar(date(2020, 1, 6), "1")])
    monkeypatch.setattr(backfill, "_fed", lambda: "d,r\n2020-01-07,1.31\n2020-01-08,\n")
    now = datetime(2020, 1, 10, 6, tzinfo=UTC)
    assert backfill.main(tmp_path, now, ["POUND"]) == 1
    assert [b.day for b in bars.daily(path, POUND)] == [date(2020, 1, 6), date(2020, 1, 7)]


def test_the_command_fills_a_studied_lines_day_and_names_a_symbol_it_does_not_know(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    studied = next(line for line in STUDIED if line not in LINES and line.venue == "LSE")
    path = tmp_path / keeper.HOT
    with bars.writing(path) as held:
        held.days(studied, [bar(date(2025, 10, 23), "10")])
    monkeypatch.setattr(backfill, "_broker", lambda *_: lambda *_: [bar(LOST, "10")])
    now = datetime(2026, 11, 17, 6, tzinfo=UTC)
    assert backfill.main(tmp_path, now, [studied.symbol, str(LOST)]) == 0
    assert [b.day for b in bars.daily(path, studied)] == [date(2025, 10, 23), LOST]
    assert backfill.main(tmp_path, now, ["NOSUCH", str(LOST)]) == 1
    assert "NOSUCH" in capsys.readouterr().err


def _pence(path: Path, days: list[date]) -> None:
    """Plant held days in another unit, as an old write left them (the writer now refuses them)."""
    with bars.writing(path) as held:
        held.days(ISF, [bar(d, str(10 + d.day % 3)) for d in _ISF_DAYS])
    one = bars.opened(bars.files(path)[bars.DAILY])
    for day in days:
        one.execute(
            "UPDATE bar SET open = '1100', high = '1101', low = '1099', close = '1100'"
            " WHERE symbol = ? AND at = ?",
            (ISF.symbol, day.toordinal()),
        )
    one.close()


_ISF_DAYS = [d for d in venues.sessions(ISF.venue, date(2022, 1, 3), date(2026, 11, 16))]


def test_held_days_in_another_unit_are_set_aside_and_asked_again_and_a_long_run_is_named(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    odd = [_ISF_DAYS[300], _ISF_DAYS[700]]
    _pence(path, odd)
    asks = backfill.ordered(lambda _l, d: [bar(d, "11")], lambda *_: pytest.fail("archive asked"))
    aside, filled, unfilled, lasting = backfill.reset(path, [ISF], asks, TODAY)
    assert len(aside) == 2 and len(filled) == 2 and not unfilled and not lasting
    assert [b.day for b in bars.daily(path, ISF)] == _ISF_DAYS and not bars.daily(
        path, ISF, bars.UNDER
    )
    kept = bars.opened(bars.files(path)[bars.DAILY])
    assert kept.execute("SELECT count(*) FROM correction WHERE close = '1100'").fetchone() == (2,)
    kept.close()
    assert backfill.reset(path, [ISF], asks, TODAY) == ([], [], [], [])
    held = tmp_path / "gone" / bars.LIVE
    _pence(
        held, _ISF_DAYS[400:430]
    )  # a stretch longer than a short run: named, left, not set aside
    nothing = backfill.ordered(lambda *_: Refused("none"), lambda *_: [])
    aside, filled, unfilled, lasting = backfill.reset(held, [ISF], nothing, TODAY)
    assert not aside and not filled and lasting and len(bars.daily(held, ISF)) == len(_ISF_DAYS)
    stray = tmp_path / "stray" / bars.LIVE
    _pence(stray, [_ISF_DAYS[500]])
    aside, filled, unfilled, _ = backfill.reset(stray, [ISF], nothing, TODAY)
    assert len(aside) == 1 and not filled and len(unfilled) == 1
    assert len(bars.daily(stray, ISF, bars.UNDER)) == 1


def test_old_rows_with_dividends_out_are_replaced_by_the_archives_as_traded_ones_and_kept_as_corrections(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    feb = [date(2011, 2, 1), date(2011, 2, 2), date(2011, 2, 3), date(2011, 2, 4)]
    with bars.writing(path, Source.DATABASE) as old:
        old.days(ISF, [bar(feb[0], "22"), bar(feb[1], "23"), bar(feb[3], "21")])
        old.days(SPY, [bar(feb[0], "100")])
    with bars.writing(path, Source.IBKR) as broker:
        broker.days(ISF, [bar(feb[2], "24")])
    traded = {feb[0]: "24", feb[1]: "25", feb[2]: "26"}  # the archive lacks feb[3]
    asked: list[str] = []

    def whole(line: Line) -> Answer:
        asked.append(line.symbol)
        if line == SPY:
            return Refused("the archive was busy")
        return [bar(d, c) for d, c in traded.items()]

    replaced, named = backfill.adopt(path, [SPY, ISF], whole, 5)
    assert replaced == ["ISF: 2 days"]
    assert [n.split(":")[0] for n in named] == ["SPY", "ISF"] and "the archive was busy" in named[0]
    held = {b.day: b.close for b in bars.daily(path, ISF)}
    assert held == {feb[0]: 24, feb[1]: 25, feb[2]: 24, feb[3]: 21}
    assert bars.by_day(path, ISF)[feb[2]] == Source.IBKR, "the broker's day is untouched"
    assert bars.by_day(path, ISF)[feb[3]] == Source.DATABASE, "a day the archive lacks stands"
    with closing(bars.opened(bars.files(path)[bars.DAILY], reader=True)) as one:
        shown = "SELECT close FROM correction WHERE symbol = 'ISF' ORDER BY at"
        kept = one.execute(shown).fetchall()
    assert [Decimal(c) for (c,) in kept] == [22, 23]
    again, _ = backfill.adopt(path, [ISF], whole, 5)
    assert again == [] and {b.day: b.close for b in bars.daily(path, ISF)} == held


def test_an_archive_close_in_dollars_never_replaces_a_london_day_and_a_taken_one_is_mended(
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    a, b, c = date(2011, 2, 1), date(2011, 2, 2), date(2011, 2, 3)
    with bars.writing(path, Source.DATABASE) as old:
        old.days(ISF, [bar(a, "8.30"), bar(b, "8.40"), bar(c, "8.50")])
    with bars.writing(path, Source.ARCHIVE) as taken:
        taken.daily(ISF, [bar(c, "11.37")])  # an earlier run took a dollar close, rate unknown
    with bars.writing(path, Source.FED_NOON) as fed:
        fed.days(POUND, [bar(d, "1.3377") for d in (a, b, c)])
    answer = [bar(a, "11.1029"), bar(b, "8.35"), bar(c, "11.37")]
    replaced, named = backfill.adopt(path, [ISF], lambda _line: answer, 5)
    held = {x.day: x.close for x in bars.daily(path, ISF)}
    assert held == {a: Decimal("8.30"), b: Decimal("8.35"), c: Decimal("8.50")}
    assert replaced == ["ISF: 1 dollar days mended from the old row", "ISF: 1 days"]
    assert any(f"{a}" in n and "8.30" in n for n in named)


def test_a_dollar_line_whose_old_row_stands_off_by_the_pounds_rate_is_replaced_and_a_jump_is_not(
    tmp_path: Path,
) -> None:
    """EWU, 25 Dec 2026: 966 of its old dividend-adjusted days stood off the traded close by about
    the pound's rate, were called dollars, and stayed spliced among the days replaced."""
    path = tmp_path / bars.LIVE
    a, b = date(2011, 2, 1), date(2011, 2, 2)
    with bars.writing(path, Source.DATABASE) as old:
        old.days(SPY, [bar(a, "100"), bar(b, "100")])
    with bars.writing(path, Source.FED_NOON) as fed:
        fed.days(POUND, [bar(d, "1.3377") for d in (a, b)])
    answer = [bar(a, "133.77"), bar(b, "170")]
    replaced, named = backfill.adopt(path, [SPY], lambda _line: answer, 5)
    assert {x.day: x.close for x in bars.daily(path, SPY)} == {
        a: Decimal("133.77"),
        b: Decimal(100),
    }
    assert replaced == ["SPY: 1 days"]
    assert any(f"{b}" in n for n in named) and not any(f"SPY {a}" in n for n in named)


def test_each_old_day_the_archive_replaces_is_kept_in_a_record_with_its_old_and_new_close_and_a_second_run_adds_none(  # noqa: E501 - the check is named by the card
    tmp_path: Path,
) -> None:
    path = tmp_path / bars.LIVE
    feb = [date(2011, 2, 1), date(2011, 2, 2), date(2011, 2, 3)]
    with bars.writing(path, Source.STOOQ_DAILY) as old:  # an old store's dividends-out rows
        old.days(SPY, [bar(feb[0], "64"), bar(feb[1], "65")])
    with bars.writing(path, Source.ARCHIVE) as archive_round:
        archive_round.daily(SPY, [bar(feb[2], "103")])
    traded = [bar(feb[0], "100"), bar(feb[1], "101"), bar(feb[2], "103")]
    for run, added in ((1, ["SPY: 2 days"]), (2, [])):
        assert backfill.adopt(path, [SPY], lambda _line: traded, 5) == (added, []), run
        with backfill.replaced_at(path).open(newline="") as kept:
            rows = [(*r.values(),) for r in csv.DictReader(kept)]
        assert [(*r[:3], Decimal(r[3]), r[4], Decimal(r[5])) for r in rows] == [
            ("SPY", SPY.venue, str(day), Decimal(old), Source.STOOQ_DAILY.value, Decimal(new))
            for day, old, new in ((feb[0], "64", "100"), (feb[1], "65", "101"))
        ]
