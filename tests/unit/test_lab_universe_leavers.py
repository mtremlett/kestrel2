"""The shares that left the research list, counted once a week (RB-570)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab import universe

FRIDAY = date(2026, 11, 13)
STAYS, LEAVES, NEVER = universe.SP500[:3]


def _ask(line: Line, day: date) -> tuple[Bar, ...]:
    """Ten clean sessions; the archive never answers for the third share."""
    if line.symbol == NEVER.symbol:
        raise TimeoutError("the archive did not answer")
    price = Decimal(100)
    days = venues.sessions(line.venue, day - timedelta(14), day - timedelta(1))
    return tuple(Bar(d, price, price, price, price, 1000) for d in days)


def test_the_first_night_of_a_week_tells_how_many_leavers_still_read_and_names_the_rest(
    tmp_path: Path,
) -> None:
    def night(day: date, *lines: Line) -> str:
        return universe.nightly(tmp_path, day, lines, _ask, noon=lambda _: "noon")

    assert "leaver" not in night(FRIDAY, STAYS, LEAVES, NEVER)  #: nobody has left yet
    monday = night(FRIDAY + timedelta(3), STAYS)
    assert "1 of 2 leavers keep their prices" in monday, monday
    assert f"none held of {NEVER.venue}:{NEVER.symbol}" in monday, monday
    assert LEAVES.symbol not in monday.split("leavers")[1]
    assert monday.endswith("; noon")
    assert "leaver" not in night(FRIDAY + timedelta(4), STAYS)  #: once a week is enough
    # a Monday the PC was off costs no week: the first night that runs tells it
    assert "1 of 2 leavers keep their prices" in night(FRIDAY + timedelta(12), STAYS)
