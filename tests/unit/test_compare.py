"""How an old store's bars meet those the store holds: half or more differing refuses them all."""

from __future__ import annotations

from datetime import date

from desk.compare import doubt


def test_bars_half_of_which_differ_from_those_held_are_not_kept() -> None:
    """Exactly half of the bars met differing is half or more: none kept; fewer than half keeps."""
    days = [date(2026, 11, 13), date(2026, 11, 12)]
    held = "2 of the 4 bars already held for the same moments differ: another clock or another"
    said = f"{held} instrument (on 2026-11-12, 2026-11-13); none kept"
    assert doubt(4, days) == said
    assert doubt(5, days) is None
