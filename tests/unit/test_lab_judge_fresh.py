"""RB-389: a paper ticket is made on the desk's own prices to the last finished session, refused by
name when they are older or do not join; the board's own prices stay frozen where they were."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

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
    judge_ticket,
    judge_top,
    ladder,
)
from lab.judge_final import Final, Verdict

BLEND, FX = "trend blend", Decimal("0.8")
DAYS = venues.sessions("US", date(2025, 9, 1), date(2026, 12, 18))
MONDAY = datetime(2026, 12, 21, 20, tzinfo=UTC)  #: Monday's session still trading
FUNDS = judge_board.funds()


def _bars(line: Line, days: Sequence[date] = DAYS) -> list[Bar]:
    """US and developed shares rise; the last, cash, stands still, and so do the others."""
    rising = line.symbol.removesuffix(TAG) in [f.symbol for f in FUNDS[:2]]
    at = [Decimal(100) + (Decimal(k) / 10 if rising else 0) for k in range(len(days))]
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
    judge_final.record(tmp_path, BLEND, Final(Verdict.PASSED, (), None), {}, MONDAY)
    judge_results.keep(tmp_path, BLEND, "passed", {}, MONDAY.date(), ladder_now)
    return tmp_path


def _make(home: Path, door: judge_fresh.Door, now: datetime = MONDAY) -> list[date]:
    made = judge_ticket.make(BLEND, door, home / ROOT, FX, home, now)
    assert made
    kept = (home / ROOT / judge_ticket.TICKETS).read_text(encoding="utf-8").splitlines()
    return [date.fromisoformat(json.loads(row)["order"][:10]) for row in kept]


def test_a_ticket_is_made_on_the_last_finished_session_and_the_board_still_ends_where_it_was_frozen(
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
        ("100", "a unit or a split"),
        ("0.01", "a unit or a split"),
        ("0.5", "a unit or a split"),
        ("1.2", "dividends do not join"),
        ("0.85", "dividends do not join"),
    ],
)
def test_a_join_that_jumps_is_refused_by_name(tagged: bool, times: str, why: str) -> None:
    """Pence joined to pounds, a split, or a dividend in one series alone, at the frozen end."""
    joined = DAYS[DAYS.index(ladder.END) + 1]
    (said,) = judge_fresh.faults(_changed(tagged, joined, times), MONDAY)
    assert why in said
    assert "VTI" in said
    assert str(joined) in said


def test_a_dividend_paid_is_no_fault() -> None:
    """The fund falls by its dividend on the day; its twin does not."""
    assert judge_fresh.faults(_changed(False, DAYS[-1], "0.96"), MONDAY) == ()


def test_the_top_five_read_the_weather_now_and_judge_no_figure_on_it(home: Path) -> None:
    """The run's day is the last finished session's, so its places may have a ticket; no
    strategy's figure moves by a price after the frozen end."""
    rungs: dict[str, list[object]] = {n: [True, 1.0, 1.0] for n in judge_counted.landed()}
    judge_results.keep(home, BLEND, "passed", rungs, MONDAY.date(), judge_counted.mark())
    board, fresh = history_bars.reader(home), judge_fresh.reader(home, MONDAY)
    alone, both = judge_top.rank(home, board, MONDAY), judge_top.rank(home, board, MONDAY, fresh)
    assert (alone["day"], both["day"]) == ("2026-11-13", "2026-12-18")
    assert both["weather"] == "up"
    assert alone["figures"] == both["figures"]
    assert BLEND in both["figures"]
    assert judge_top.on_trial(home, DAYS[-1]) == (BLEND,)
