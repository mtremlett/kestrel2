"""The day's order test comes round to a geared line the desk trades (RB-1115)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import ISF, LISTED, MON, _run, _world

from desk import archive, bars, conformance, keeper, listing, venues
from desk.bars import Five
from desk.conformance_parts import Unpriced
from desk.lines import LINES, REFERENCE, Line
from desk.store import Bar

LONDON = [x for x in LINES if (x.venue, x.retail) == ("LSE", True)]
BUSY, DEAR, CHEAP = [x for x in LONDON if (x.leverage, x.currency) == (1, "GBP")][:3]
DOLLAR = next(x for x in LONDON if (x.leverage, x.currency) == (1, "USD"))
GEARED = next(x for x in LONDON if x.leverage > 1 and x.currency == "GBP")
#: each line's close and the shares it traded: the geared one is no kind but its own
LAST = {BUSY: (50, 100_000), DEAR: (200, 10), CHEAP: (5, 10), DOLLAR: (40, 10), GEARED: (20, 10)}
FX = {"GBP": Decimal(1), "USD": Decimal("0.8")}
DAYS = (
    date(2026, 12, 29),
    date(2026, 12, 30),
    date(2026, 12, 31),
    date(2027, 1, 4),
    date(2027, 1, 5),
)


def test_a_geared_line_is_offered_to_the_order_test_and_bought_within_five_sessions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    offered: list[Line] = []

    def planned(lines: list[Line], *_: object) -> conformance.Plan:
        offered.extend(lines)
        raise Unpriced("seen enough")

    with monkeypatch.context() as patch:
        _world(patch)
        base = next(x for x in LISTED.values() if getattr(x, "line", None) == ISF)
        listed = {**LISTED, GEARED.symbol: replace(base, line=GEARED)}
        patch.setattr(listing, "read", lambda _lines, _door: listed)
        patch.setattr(conformance, "plan", planned)
        _run(tmp_path, MON, "london")
    assert GEARED in offered

    def saved(
        _home: Path, day: date, lines: list[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], set[Line]]:
        before = venues.sessions("LSE", day - timedelta(days=14), day - timedelta(days=1))[-1]
        return {x: (Bar(before, *(Decimal(LAST[x][0]),) * 4, LAST[x][1]),) for x in lines}, set()

    monkeypatch.setattr(keeper, "saved", saved)
    monkeypatch.setattr(archive, "fetch", lambda *_: pytest.fail("the archive was asked"))

    def buys(day: date) -> Line:
        at = datetime(day.year, day.month, day.day, 9, tzinfo=UTC)
        monkeypatch.setattr(
            bars, "five", lambda _p, line, *_: (Five(at, *(Decimal(LAST[line][0]),) * 4, 1),)
        )
        run = conformance.plan(list(LAST), REFERENCE[0], day, FX, "1000", tmp_path)
        return run.second.line

    assert GEARED in [buys(day) for day in DAYS]
