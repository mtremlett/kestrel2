"""The day's order test comes round the open, the middle and the close (RB-1115)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

from desk import conformance, paper
from desk import conformance_tape as tape


def _let_through(root: Path, market: str, at: datetime) -> bool:
    """Whether the run's own hour lets it on to the day's cap, the day's runs all made."""
    for n in range(tape.RUNS_A_DAY):
        began = at.replace(hour=1) + timedelta(minutes=20 * n)
        (root / f"trades-{market}-{began:%Y%m%d-%H%M}.csv").write_text("at\n")
    held = conformance._barred(root, market, at, cast(paper.Door, None))
    assert held is not None
    return "runs are made today" in held[1]


def test_the_days_order_test_hour_goes_round_the_open_middle_and_close_of_each_market(
    tmp_path: Path,
) -> None:
    turns = (  # London's and New York's hour of each day, UK time (UTC: the UK is on GMT)
        (datetime(2026, 12, 29, tzinfo=UTC), (9, 30), (15, 0)),
        (datetime(2026, 12, 30, tzinfo=UTC), (12, 0), (17, 30)),
        (datetime(2026, 12, 31, tzinfo=UTC), (9, 30), (19, 30)),  # London shuts at 12:30
        (datetime(2027, 1, 5, tzinfo=UTC), (12, 0), (17, 30)),
        (datetime(2027, 1, 6, tzinfo=UTC), (14, 0), (19, 30)),
        (datetime(2027, 3, 17, tzinfo=UTC), (12, 0), (15, 0)),  # New York shuts 20:00 UK
        (datetime(2027, 11, 26, tzinfo=UTC), (12, 0), (15, 0)),  # its half day, 18:00 UK
    )
    for day, london, us in turns:
        for market, (hour, minute) in (("london", london), ("us", us)):
            at = day.replace(hour=hour, minute=minute)
            early = at - timedelta(minutes=1)
            assert not _let_through(tmp_path, market, early), f"{market} {early}: too soon"
            assert _let_through(tmp_path, market, at), f"{market} {at}: its turn"
    quiet = tmp_path / "quiet"
    quiet.mkdir()
    for minute, late in ((0, False), (29, False), (30, True)):  # London's turn is 12:00
        at = datetime(2026, 12, 30, 11 if not minute else 12, minute, tzinfo=UTC)
        assert ("no UK run begun" in tape.told(quiet, at)) is late, at
