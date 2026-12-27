"""His evening message sets the day against his £100 and £1,000 a day goals (his 22 Dec)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, day, gateway, messenger
from desk.gateway import Known, State
from desk.orders import Charges

NINE = datetime(2026, 11, 16, 21, 5, tzinfo=UTC)  #: a Monday's evening hour; a UK clock is UTC
READY = Known(State.READY, gateway.ANSWERED)


def _told(root: Path, profit: str, costs: str) -> str:
    """The evening message over one day on record: its profit after costs, and those costs."""
    charges = Charges(Decimal(costs), *[Decimal(0)] * 4)
    zero = Decimal(0)
    kept = day.Record(NINE.date(), Decimal(profit), charges, zero, (), zero, 0, (), 0)
    book._write(root / day.RECORDS, [day.HEADER, day._row(kept)])
    told = messenger.evening(root, NINE, READY, Mock(side_effect=range(1, 9)))
    assert told is not None
    return told.text


def test_a_day_under_100_names_its_cause(tmp_path: Path) -> None:
    """Short of £100: the gap to both goals and the biggest cause; at £100 or over, no cause."""
    eaten = _told(tmp_path / "eaten", "40", "1002")
    assert "£60.00 short of £100" in eaten, eaten
    assert "£960.00 short of £1,000" in eaten, eaten
    assert "cause: costs of £1,002.00" in eaten, eaten
    lost = _told(tmp_path / "lost", "-500", "2")
    assert "£600.00 short of £100" in lost, lost
    assert "cause: the trades lost £498.00 before costs" in lost, lost
    good = _told(tmp_path / "good", "150", "2")
    assert "£850.00 short of £1,000" in good, good
    assert "cause:" not in good and "short of £100" not in good, good
