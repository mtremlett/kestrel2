"""The day's order test comes round to each kind of line the desk trades (RB-1115)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import archive, bars, conformance, keeper, venues
from desk.bars import Five
from desk.lines import LINES, REFERENCE, Line
from desk.store import Bar

PLAIN = [x for x in LINES if (x.venue, x.leverage, x.retail) == ("LSE", 1, True)]
POUNDS = [x for x in PLAIN if x.currency == "GBP"]
BUSY, DEAR, CHEAP = POUNDS[:3]
DOLLAR = next(x for x in PLAIN if x.currency == "USD")
#: each line's close and the shares it traded
LAST = {BUSY: (50, 100_000), DEAR: (200, 10), CHEAP: (5, 10), DOLLAR: (40, 10)}
GEARED = next(x for x in LINES if x.symbol == "3LGO")
LAST[GEARED] = (100, 1_000_000)  #: it trades the most money of all
FX = {"GBP": Decimal(1), "USD": Decimal("0.8")}
DAYS = (
    date(2026, 12, 29),
    date(2026, 12, 30),
    date(2026, 12, 31),
    date(2027, 1, 4),
    date(2027, 1, 5),
)


def _rota(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Callable[[date, list[Line]], Line]:
    def saved(
        _home: Path, day: date, lines: list[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], set[Line]]:
        before = venues.sessions("LSE", day - timedelta(days=14), day - timedelta(days=1))[-1]
        return {x: (Bar(before, *(Decimal(LAST[x][0]),) * 4, LAST[x][1]),) for x in lines}, set()

    monkeypatch.setattr(keeper, "saved", saved)
    monkeypatch.setattr(archive, "fetch", lambda *_: pytest.fail("the archive was asked"))

    def buys(day: date, lines: list[Line]) -> Line:
        monkeypatch.setattr(
            bars,
            "five",
            lambda _p, line, *_, at=datetime(day.year, day.month, day.day, 9, tzinfo=UTC): (
                Five(at, *(Decimal(LAST[line][0]),) * 4, 1),
            ),
        )
        run = conformance.plan(lines, REFERENCE[0], day, FX, "1000", tmp_path)
        return run.second.line

    return buys


def test_four_sessions_buy_the_busiest_the_dearest_the_cheapest_and_the_dollar_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    buys = _rota(monkeypatch, tmp_path)
    bought = [buys(day, list(LAST)) for day in DAYS[:4]]
    assert [x.symbol for x in bought] == [x.symbol for x in (BUSY, DEAR, CHEAP, DOLLAR)]
    #: a turn with no line of its kind takes the busiest: here no dollar line
    assert buys(DAYS[3], [BUSY, DEAR, CHEAP]) == BUSY
    assert buys(date(2026, 12, 23), list(LAST)) == BUSY  #: before the rota's first turn


def test_the_fifth_session_buys_a_geared_line_and_no_other_turn_does(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    buys = _rota(monkeypatch, tmp_path)
    assert [buys(day, list(LAST)) == GEARED for day in DAYS] == [False] * 4 + [True]
    #: no geared line free: the fifth and the tenth turn take the busiest, the rota five long
    assert [buys(x, [BUSY, DEAR, CHEAP]) for x in (DAYS[4], date(2027, 1, 12))] == [BUSY] * 2
