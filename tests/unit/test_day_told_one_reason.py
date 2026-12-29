"""A reason that called two halts is told once (RB-705)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, day, day_told, halt
from desk.orders import Charges

FIRST = datetime(2026, 12, 21, 7, 15, tzinfo=UTC)
SECOND = FIRST + timedelta(minutes=52)
WHY = "the pre-flight is NO-GO: the last deep run: ValueError: RED: SIMCITY RED, 2026-12-21 04:55 "
LONG = WHY + "UTC. The desk lived 40 seeded worlds, 78200 days, at the pretend broker. " * 3


def _said(root: Path, reasons: tuple[str, str], on: date) -> str:
    """Why the day did not count, told of two halts called on the 21st."""
    for at, why in zip((FIRST, SECOND), reasons, strict=True):
        halt.stop(root, Mock(cancel=lambda: ()), at, why, by="the pre-flight")
    none = Decimal(0)
    lost = day.Record(on, none, Charges(*[none] * 5), none, (), none, 0, (FIRST, SECOND), 0)
    book._write(root / day.RECORDS, [day.HEADER, day._row(lost)])
    return day_told.lost(root, lost).splitlines()[0]


def test_two_halts_of_one_reason_tell_it_once_with_both_their_moments(tmp_path: Path) -> None:
    """22 December: the same words twice, 246 characters of the message. Both moments stay, and
    two halts of different reasons each tell their own."""
    for on, name in ((date(2026, 12, 22), "Mon 21 Dec "), (date(2026, 12, 21), "")):
        said = _said(tmp_path / str(on), (LONG, LONG), on)
        assert said.count("SIMCITY RED") == 1, f"the reason is told twice: {said}"
        assert f"called {name}07:15 UTC and {name}08:07 UTC: the pre-flight" in said, said
        assert len(said) < 330, said
    apart = _said(tmp_path / "apart", (LONG, "a second fall in New York"), date(2026, 12, 21))
    assert "called 07:15 UTC: the pre-flight is NO-GO" in apart
    assert "called 08:07 UTC: a second fall in New York" in apart
