"""The five judged funds' half spreads over thirteen weeks, by one command (RB-649)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal

from desk import spreads, venues
from desk.lines import Line
from desk.store import Refused

DAY = date(2026, 11, 16)
FIVE = ["VUAG", "CSP1", "EQQQ", "SGLN", "IBTM"]
Asked = tuple[Line, date]


def _quotes(wide: str) -> dict[str, Decimal]:
    """The half spread by window, per cent of a middle of 100: wide at the open, tight later."""
    return {"open": Decimal(wide), "noon": Decimal("0.02"), "close": Decimal("0.04")}


def test_one_command_measures_the_five_funds_over_thirteen_weeks_and_names_each_week_it_lacks() -> (
    None
):
    seen: list[Asked] = []

    def ask(wanted: Sequence[Asked]) -> Mapping[Asked, tuple[spreads.Quote, ...] | Refused]:
        seen.extend(wanted)
        given: dict[Asked, tuple[spreads.Quote, ...] | Refused] = {}
        for line, day in wanted:
            if line.symbol == "SGLN" or (line.symbol, day) == ("IBTM", DAY):
                given[(line, day)] = Refused("the broker has no quotes")
                continue
            session = venues.hours("LSE", day - timedelta(4))  #: one session of that week
            half = _quotes("0.30" if line.symbol == "EQQQ" else "0.06")
            at: dict[str, datetime] = {
                "open": session.open + timedelta(minutes=5),
                "noon": session.open + timedelta(hours=4),
                "close": session.close - timedelta(minutes=5),
            }
            given[(line, day)] = tuple((at[w], 100 - half[w], 100 + half[w]) for w in at)
        return given

    said = spreads.thirteen_weeks(DAY, ask)
    assert sorted({line.symbol for line, _ in seen}) == sorted(FIVE)
    weeks = [DAY - timedelta(weeks=n) for n in range(13)]
    for symbol in FIVE:
        assert sorted(day for line, day in seen if line.symbol == symbol) == sorted(weeks)
    rows = {row.split()[0]: row for row in said.splitlines() if row.split()[0] in FIVE}
    assert list(rows) == FIVE, said
    #: per fund: weeks read, then the middle and the worst tenth at the open, the close, all day
    assert "13 of 13 weeks" in rows["VUAG"]
    assert "open 0.0600 0.0600" in rows["VUAG"] and "close 0.0400 0.0400" in rows["VUAG"]
    assert "day 0.0400 0.0600" in rows["VUAG"]
    assert "open 0.3000 0.3000" in rows["EQQQ"]
    assert "12 of 13 weeks" in rows["IBTM"] and str(DAY) in rows["IBTM"]
    assert "0 of 13 weeks" in rows["SGLN"] and "not measured" in rows["SGLN"]
    assert "the broker has no quotes" in rows["SGLN"]
