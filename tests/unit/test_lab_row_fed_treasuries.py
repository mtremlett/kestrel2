"""g2397's page: Treasuries held over the three days round each scheduled Fed meeting."""

from datetime import date

import numpy as np

from desk import venues
from lab import card_rows
from lab.card_anchors import listed
from lab.card_dates import Window


def test_treasuries_are_held_from_two_sessions_before_each_fed_meeting_to_one_after() -> None:
    """The page's Wednesday case, one with a holiday, and every meeting the desk lists."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert "g2397" in names, "page with no row: g2397"
    row = card_rows.one("g2397")
    assert (row.lines, row.fill) == (("IEF",), "same_close")
    assert isinstance(row.when, Window)
    assert row.when.dates == tuple(day for day in listed("fed_meetings") if day.year >= 2002)
    held = {
        (date(2023, 6, 1), date(2023, 6, 30)): ["2023-06-12", "2023-06-13", "2023-06-14"],
        (date(2025, 6, 2), date(2025, 6, 30)): ["2025-06-16", "2025-06-17", "2025-06-18"],
        (date(2023, 8, 1), date(2023, 8, 31)): [],
    }
    for (first, last), days in held.items():
        sessions = venues.sessions("US", first, last)
        inside = np.flatnonzero(row.decide(np.full((len(sessions), 1), np.nan), sessions)[:, 0])
        assert [str(sessions[n]) for n in inside] == days
