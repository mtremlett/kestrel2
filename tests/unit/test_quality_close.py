"""A session just shut is not yet due: its bars are still on their way."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from test_quality import SPY, seeded

from desk import quality, venues
from desk.quality_kinds import Kind


def test_a_session_just_shut_is_not_yet_due(tmp_path: Path) -> None:
    """28 Dec 21:04: red on the phone, four minutes after New York shut."""
    path = seeded(tmp_path, set())
    shut = venues.hours(SPY.venue, date(2026, 11, 17)).auction
    assert quality.behind(path, SPY, "daily", shut + timedelta(minutes=4)) is None
    late = quality.behind(path, SPY, "daily", shut + timedelta(minutes=31))
    assert late is not None and late.kind is Kind.STALE
