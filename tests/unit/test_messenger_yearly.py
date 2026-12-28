"""His evening message says the day's profit as a yearly rate on the desk's pot (RB-949)."""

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


def _told(root: Path, profit: str) -> str:
    """The evening message over one day on record, its profit after costs as given."""
    zero = Decimal(0)
    charges = Charges(Decimal(2), *[zero] * 4)
    kept = day.Record(NINE.date(), Decimal(profit), charges, zero, (), zero, 0, (), 0)
    book._write(root / day.RECORDS, [day.HEADER, day._row(kept)])
    told = messenger.evening(root, NINE, READY, Mock(side_effect=range(1, 9)))
    assert told is not None
    return told.text


def test_the_evening_message_gives_the_days_profit_as_a_yearly_rate_on_the_pot(
    tmp_path: Path,
) -> None:
    """£40 a day on the £234,000 pot, 252 trading days a year, is 4.3% a year; a £500 loss
    is -53.8%; £150 is 16.2%."""
    assert "4.3% a year on the £234,000 pot" in _told(tmp_path / "a", "40")
    assert "-53.8% a year on the £234,000 pot" in _told(tmp_path / "b", "-500")
    assert "16.2% a year on the £234,000 pot" in _told(tmp_path / "c", "150")
