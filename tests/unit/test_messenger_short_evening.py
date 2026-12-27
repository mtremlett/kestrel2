"""The evening message reaches his phone short, whole on the record (RB-705)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import book, day, gateway, halt, messenger
from desk.broker import Fill
from desk.gateway import Known, State
from desk.orders import Charges

MON = datetime(2026, 11, 16, 8, tzinfo=UTC)  #: a Monday both venues trade; a UK clock is UTC
NINE = MON.replace(hour=21, minute=5)
READY = Known(State.READY, gateway.ANSWERED)


def _record(root: Path, on: date, profit: str) -> None:
    """One day on record, its costs two pounds and the market flat."""
    zero = Decimal(0)
    costs = Charges(Decimal(2), zero, zero, zero, zero)
    kept = day.Record(on, Decimal(profit), costs, zero, (), zero, 0, (), 0)
    book._write(root / day.RECORDS, [day.HEADER, day._row(kept)])


def test_a_quiet_evening_is_two_short_lines_on_his_phone_and_whole_on_the_record(
    tmp_path: Path,
) -> None:
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent)

    _record(tmp_path, NINE.date(), "40")
    book._record(tmp_path, [Fill("X1", "o", "VUSA", 10, Decimal(80), NINE.date())])
    told = messenger.evening(tmp_path, NINE, READY, post)
    rows = sent[0].splitlines()
    assert len(rows) == 2, f"a quiet evening is {len(rows)} lines on his phone: {sent[0]}"
    assert all(len(row) <= 60 for row in rows), rows
    assert "£40.00" in rows[0] and "£60.00 short" in rows[1], rows
    assert told is not None and "🟢 bought 10 VUSA" in told.text  #: the record keeps it whole
    # a gateway not ready and a halt in force are never dropped for shortness
    halted = tmp_path / "halted"
    _record(halted, NINE.date(), "40")
    halt.call(halted, MON, "a price looked wrong", "the audit")
    gone = Known(State.HIS, "the paper gateway did not answer.")
    messenger.evening(halted, NINE, gone, post)
    rows = sent[1].splitlines()
    assert 3 <= len(rows) <= 5, f"an evening with a halt is {len(rows)} lines: {sent[1]}"
    assert "halt" in sent[1].lower() and "gateway" in sent[1].lower(), sent[1]
