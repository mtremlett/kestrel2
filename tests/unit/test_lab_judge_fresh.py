"""RB-389: a paper ticket is made on the desk's own prices to the last finished session, refused by
name when they are older or do not join; the board's own prices stay frozen where they were."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from last_year import answered

from desk import bars, venues
from desk.command import ROOT
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    history_bars,
    judge_board,
    judge_counted,
    judge_final,
    judge_fresh,
    judge_results,
    judge_rung_command,
    judge_ticket,
    judge_top,
    ladder,
)
from lab.judge_final import Final, Verdict

BLEND, FX = "trend blend", Decimal("0.8")
DAYS = venues.sessions("US", date(2025, 9, 1), date(2026, 12, 18))
MONDAY = datetime(2026, 12, 21, 20, tzinfo=UTC)  #: Monday's session still trading
FUNDS = judge_board.funds()


def _bars(line: Line, days: Sequence[date] = DAYS, dip: int = 250) -> list[Bar]:
    """US and developed shares rise, developed dipping for thirty days, so a rule has trades of its
    own; the last, cash, stands still, and so do the others."""
    rising = line.symbol.removesuffix(TAG) in [f.symbol for f in FUNDS[:2]]
    at = [Decimal(100) + (Decimal(k) / 10 if rising else 0) for k in range(len(days))]
    if line.symbol.removesuffix(TAG) == FUNDS[1].symbol:
        at[dip : dip + 30] = [close - 10 for close in at[dip : dip + 30]]
    return [Bar(d, c, c, c, c, 0) for d, c in zip(days, at, strict=True)]


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """The store as the nightly refresh leaves it on a Monday, and one strategy passed."""
    with bars.writing(tmp_path / bars.LIVE) as opened:
        for fund in FUNDS:
            for line in (fund, replace(fund, symbol=fund.symbol + TAG)):
                opened.days(line, _bars(line))
    (tmp_path / ROOT).mkdir()
    ladder_now = judge_counted.mark()
    judge_counted.keep(tmp_path, ladder_now, {}, (), MONDAY)
    judge_final.record(tmp_path, BLEND, Final(Verdict.PASSED, (), 1.0), {}, MONDAY)
    answered(tmp_path, BLEND)
    judge_results.keep(tmp_path, BLEND, "passed", {}, MONDAY.date(), ladder_now)
    return tmp_path


def _make(home: Path, door: judge_fresh.Door, now: datetime = MONDAY) -> list[date]:
    made = judge_ticket.make(BLEND, door, home / ROOT, FX, home, now)
    assert made
    kept = (home / ROOT / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    return [date.fromisoformat(json.loads(row)["order"][:10]) for row in kept]


def test_the_ticket_reads_on_the_board_stays_frozen(
    home: Path,
) -> None:
    """Friday's close on a Monday still trading; the board's door, on the same store, ends at the
    frozen day, and a ticket asked on it is refused by name."""
    board = history_bars.reader(home)
    assert date(2026, 11, 13) == ladder.END
    assert {board(fund)[-1].day for fund in FUNDS} == {ladder.END}
    with pytest.raises(ValueError, match=f"^{BLEND}: no paper ticket, VTI's .*2026-11-13"):
        judge_ticket.make(BLEND, board, home / ROOT, FX, home, MONDAY)
    assert set(_make(home, judge_fresh.reader(home, MONDAY))) == {DAYS[-1]}


def test_prices_one_finished_session_behind_are_refused_and_the_check_says_so(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert judge_fresh.main(home, MONDAY) == 0
    assert "FRESH: all 10 funds, dividends in, reach 2026-12-18" in capsys.readouterr().out
    closed = datetime(2026, 12, 21, 21, tzinfo=UTC)  #: Monday's session is over, its bar not held
    with pytest.raises(ValueError, match="no paper ticket, .*last finished session, 2026-12-21"):
        _make(home, judge_fresh.reader(home, closed), closed)
    assert judge_fresh.main(home, closed) == 1
    said = capsys.readouterr().out
    assert "NOT FRESH, no paper ticket can be made" in said
    assert "VTI's prices end on 2026-12-18" in said
    assert judge_fresh.main(home / "nowhere", MONDAY) == 1


def test_a_session_still_trading_is_never_read(home: Path) -> None:
    before = datetime(2026, 12, 18, 20, 59, tzinfo=UTC)  #: a minute before Friday's close
    assert judge_fresh.reader(home, before)(FUNDS[0])[-1].day == DAYS[-2]


def _changed(tagged: bool, at: date, times: str) -> judge_fresh.Door:
    """The first fund's price, or its twin's, times a number from a day on; the rest as planted."""

    def door(line: Line) -> Sequence[Bar]:
        read = _bars(line)
        if line.symbol != FUNDS[0].symbol + (TAG if tagged else ""):
            return read
        by = Decimal(times)
        return [replace(b, close=b.close * by) if b.day >= at else b for b in read]

    return door


@pytest.mark.parametrize("tagged", [False, True])
@pytest.mark.parametrize(
    ("times", "why"),
    [
        ("100", "two units"),
        ("0.01", "two units"),
        ("0.5", "a unit or a split"),
        ("1.2", "dividends do not join"),
        ("0.85", "dividends do not join"),
    ],
)
def test_a_join_that_jumps_is_refused_by_name(tagged: bool, times: str, why: str) -> None:
    """Pence joined to pounds, a split, or a dividend in one series alone, at the frozen end."""
    joined = DAYS[DAYS.index(ladder.END) + 1]
    door = _changed(tagged, joined, times)
    (said,) = judge_fresh.faults(door, MONDAY, FUNDS)
    #: a jump the size of a market's stops only the strategies on that fund (`judge_ticket.doubt`)
    assert judge_fresh.faults(door, MONDAY) == (() if times == "0.5" else (said,))
    assert why in said
    assert "VTI" in said
    assert str(joined) in said


def test_a_true_fall_since_the_frozen_end_waits_until_it_is_on_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-1118: a fund and its twin fall by 45% in a night: no fault of the other funds' prices, and
    freed by the close as traded that is on record alone."""
    at = DAYS[-3]

    def door(line: Line) -> Sequence[Bar]:
        own, by = line.symbol.removesuffix(TAG) == FUNDS[0].symbol, Decimal("0.55")
        return [replace(b, close=b.close * by) if own and b.day >= at else b for b in _bars(line)]

    assert judge_fresh.faults(door, MONDAY) == ()
    fell = next(b.close for b in door(FUNDS[0]) if b.day == at)
    for by, waits in (("1", False), ("1.8", True), ("0.5", True)):
        told = {at: fell * Decimal(by)}
        monkeypatch.setattr(judge_rung_command, "confirmed", lambda _, t=told: t)
        assert (str(at) in judge_fresh.jump(door, FUNDS[0])) is waits, by
    assert judge_fresh.jump(door, FUNDS[1]) == ""


def test_a_dividend_paid_is_no_fault() -> None:
    """The fund falls by its dividend on the day; its twin does not."""
    assert judge_fresh.faults(_changed(False, DAYS[-1], "0.96"), MONDAY) == ()


def test_the_top_five_read_the_weather_now_and_judge_no_figure_on_it(home: Path) -> None:
    """The run's day is the last finished session's, so its places may have a ticket; no
    strategy's figure moves by a price after the frozen end."""
    rungs: dict[str, list[object]] = {n: [True, 1.0, 1.0] for n in judge_counted.landed()}
    judge_results.keep(home, BLEND, "passed", rungs, MONDAY.date(), judge_counted.mark())
    (home / bars.LIVE).unlink()  #: a year more: the four kinds warm for 272 sessions
    longer = venues.sessions("US", date(2024, 9, 1), DAYS[-1])
    with bars.writing(home / bars.LIVE) as opened:
        for fund in FUNDS:
            for line in (fund, replace(fund, symbol=fund.symbol + TAG)):
                opened.days(line, _bars(line, longer, dip=400))
    board, fresh = history_bars.reader(home), judge_fresh.reader(home, MONDAY)
    alone, both = judge_top.rank(home, board, MONDAY), judge_top.rank(home, board, MONDAY, fresh)
    assert (alone["day"], both["day"]) == ("2026-11-13", "2026-12-18")
    assert both["weather"] == "up"
    assert alone["figures"] == both["figures"]
    assert BLEND in both["figures"]
    assert judge_top.on_trial(home, DAYS[-1]) == (BLEND,)


def _to(last: date, short: str = "") -> judge_fresh.Door:
    """Every fund held to `last`; the one named in `short`, and its twin, a session less."""

    def door(line: Line) -> Sequence[Bar]:
        days = venues.sessions("US", date(2025, 9, 1), last)
        return _bars(line, days[:-1] if line.symbol.removesuffix(TAG) == short else days)

    return door


@pytest.mark.parametrize(
    ("last", "now"),
    [
        (date(2026, 11, 25), datetime(2026, 11, 26, 22, tzinfo=UTC)),  #: Thanksgiving: London only
        (date(2026, 11, 25), datetime(2026, 11, 27, 17, 59, tzinfo=UTC)),  #: its half day trading
        (date(2026, 11, 27), datetime(2026, 11, 27, 18, tzinfo=UTC)),  #: shut at one, not four
        (date(2026, 11, 27), datetime(2026, 11, 29, 12, tzinfo=UTC)),  #: a weekend
        (date(2026, 12, 24), datetime(2026, 12, 28, 12, tzinfo=UTC)),  #: Christmas, then a Monday
        (date(2026, 12, 28), datetime(2026, 12, 28, 21, tzinfo=UTC)),  #: New York only
        (date(2027, 3, 12), datetime(2027, 3, 15, 19, tzinfo=UTC)),  #: New York's clock ahead
        (date(2027, 3, 15), datetime(2027, 3, 15, 20, tzinfo=UTC)),  #: so it shuts an hour sooner
    ],
)
def test_a_holiday_or_a_half_day_is_never_read_as_stale_nor_londons_day_as_new_yorks(
    last: date, now: datetime
) -> None:
    """The funds' own exchange says which session was last; one session less is still refused."""
    assert judge_fresh.faults(_to(last), now) == ()
    before = venues.sessions("US", date(2026, 11, 1), last)[-2]
    said = judge_fresh.faults(_to(before), now)
    assert len(said) == len(FUNDS)
    assert f"the last finished session, {last}" in said[0]


def test_one_fund_missing_its_last_bar_is_the_one_named() -> None:
    (said,) = judge_fresh.faults(_to(DAYS[-1], short="GLD"), MONDAY)
    assert said.startswith("GLD's prices end on 2026-12-17")


def test_a_session_every_series_lacks_since_the_frozen_end_is_refused_by_name() -> None:
    """The same hole in all twenty leaves no two of them apart: only the calendar can say."""
    lost = DAYS[-4]
    said = judge_fresh.faults(lambda ln: [b for b in _bars(ln) if b.day != lost], MONDAY)
    assert len(said) == len(FUNDS)
    assert f"VTI has no price for {lost}" in said[0]


def test_pence_in_a_fund_and_its_twin_alike_are_refused() -> None:
    """Both a hundredfold up from one day: they agree with each other, and no market does it."""
    at = DAYS[-3]

    def door(line: Line) -> Sequence[Bar]:
        return [replace(b, close=b.close * (100 if b.day >= at else 1)) for b in _bars(line)]

    assert "two units" in judge_fresh.faults(door, MONDAY)[0]


def test_a_price_store_that_is_locked_gives_no_ticket_and_says_who_waited(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refused in words, once, not by a crash nor ten waits; the next ask, unlocked, is made."""
    monkeypatch.setattr(bars, "WAIT", 0.05)
    file = bars.files(home / bars.LIVE)[bars.DAILY]
    with closing(sqlite3.connect(file, isolation_level=None)) as other:
        other.execute("PRAGMA locking_mode = EXCLUSIVE")
        other.execute("BEGIN EXCLUSIVE")
        door = judge_fresh.reader(home, MONDAY)
        (said,) = judge_fresh.faults(door, MONDAY)
        assert "VTI's prices cannot be read now" in said
        assert "locked" in said
        with pytest.raises(ValueError, match=f"^{BLEND}: no paper ticket, .*locked"):
            _make(home, door)
        assert judge_fresh.main(home, MONDAY) == 1
        assert "NOT FRESH" in capsys.readouterr().out
        other.execute("ROLLBACK")
    assert _make(home, judge_fresh.reader(home, MONDAY))


def test_no_module_that_judges_reads_the_fresh_prices() -> None:
    """Neither the board nor a file of the ladder reaches them, by any chain of imports: a verdict
    on days after the frozen end would be a trial no one counted."""
    judges = [f"lab.{path.stem}" for path in judge_counted.files()]
    reached = {path.stem for path in judge_counted.sources(["lab.judge_board", *judges])}
    assert "judge_board" in reached
    assert "judge_fresh" not in reached


def test_a_fund_whose_history_starts_years_after_the_others_is_refused_by_name() -> None:
    """One fund cut to 2023 beside nine from 2020 is named; one 15 months late is not."""
    whole = list(venues.sessions("US", date(2020, 1, 2), date(2026, 12, 18)))

    def door(cut: str, start: date) -> judge_fresh.Door:
        def read(line: Line) -> Sequence[Bar]:
            days = [d for d in whole if line.symbol.removesuffix(TAG) != cut or d >= start]
            at = [Decimal(100) + Decimal(k) / 10 for k in range(len(days))]
            return [Bar(d, c, c, c, c, 0) for d, c in zip(days, at, strict=True)]

        return read

    late = judge_fresh.faults(door("GLD", date(2023, 1, 3)), MONDAY)
    assert len(late) == 1, late
    assert late[0].startswith("GLD") and "2023-01-03" in late[0]
    assert judge_fresh.faults(door("GLD", date(2021, 4, 1)), MONDAY) == ()
