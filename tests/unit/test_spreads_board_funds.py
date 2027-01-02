"""RB-1158: the ten American funds the ladder judges on have their real half spread measured."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal

from desk import spreads, venues
from desk.lines import Line
from desk.store import Refused

DAY = date(2026, 11, 16)
TEN = ["VTI", "EFA", "EEM", "EWU", "TLT", "IEF", "GLD", "DBC", "IYR", "SHY"]
Asked = tuple[Line, date]


def test_the_ten_american_funds_half_spreads_are_measured_in_new_yorks_hours() -> None:
    seen: list[Asked] = []

    def ask(wanted: Sequence[Asked]) -> Mapping[Asked, tuple[spreads.Quote, ...] | Refused]:
        seen.extend(wanted)
        given: dict[Asked, tuple[spreads.Quote, ...] | Refused] = {}
        for line, day in wanted:
            if line.symbol == "DBC":
                given[(line, day)] = Refused("the broker has no quotes")
                continue
            session = venues.hours("US", day - timedelta(4))
            minutes = (session.open + timedelta(minutes=5), session.close - timedelta(minutes=5))
            half = Decimal("0.05")
            given[(line, day)] = tuple((at, 100 - half, 100 + half) for at in minutes)
        return given

    said = spreads.board_weeks(DAY, ask)
    assert {(line.venue, line.symbol) for line, _ in seen} == {("US", name) for name in TEN}
    rows = {row.split()[0]: row for row in said.splitlines()}
    assert sorted(rows) == sorted(TEN), said
    for name in TEN:
        if name != "DBC":
            assert "13 of 13 weeks" in rows[name], rows[name]
            assert "open 0.0500 0.0500" in rows[name] and "close 0.0500 0.0500" in rows[name]
    assert "not measured" in rows["DBC"] and "the broker has no quotes" in rows["DBC"]
