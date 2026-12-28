"""The morning message reaches his phone short, whole on the record (RB-705)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, clearance, day, gateway, halt, messenger
from desk.book import Switch
from desk.clearance import Check
from desk.gateway import Known, State
from desk.orders import Charges

MON = datetime(2026, 11, 16, 8, tzinfo=UTC)  #: a Monday both venues trade; a UK clock is UTC
READY = Known(State.READY, gateway.ANSWERED)
CAP = Decimal(10_000)


def _record(root: Path, on: date, profit: str) -> None:
    """One day on record, its costs two pounds and the market flat."""
    zero = Decimal(0)
    costs = Charges(Decimal(2), zero, zero, zero, zero)
    kept = day.Record(on, Decimal(profit), costs, zero, (), zero, 0, (), 0)
    book._write(root / day.RECORDS, [day.HEADER, day._row(kept)])


def _clear(root: Path) -> None:
    """A morning with nothing in the way: the drill done and the account check clean."""
    book.turn(root, Switch.DRILLED, MON - timedelta(days=3), "the drill")
    clearance._keep(root, (Check(MON - timedelta(minutes=55), ()),))
    _record(root, date(2026, 11, 13), "40")


def test_a_clear_morning_is_two_short_lines_on_his_phone_and_whole_on_the_record(
    tmp_path: Path,
) -> None:
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent)

    clear, halted = tmp_path / "clear", tmp_path / "halted"
    _clear(clear)
    told = messenger.morning(clear, MON, READY, post, CAP)
    rows = sent[0].splitlines()
    assert len(rows) == 2, f"a clear morning is {len(rows)} lines on his phone: {sent[0]}"
    assert all(len(row) <= 60 for row in rows), rows
    assert "ready" in rows[0].lower() and "40" in rows[1], rows
    assert told is not None and "Holding the market" in told.text  #: the record keeps it whole
    assert messenger.deliveries(clear)[0].text == told.text
    # what stops the day is never dropped for shortness: each is there, in five lines at most
    _clear(halted)
    book.turn(halted, Switch.ON, MON - timedelta(hours=9), "his word")
    halt.call(halted, MON - timedelta(hours=2), "a price looked wrong", "the audit")
    messenger.morning(halted, MON, READY, post, CAP)
    rows = sent[1].splitlines()
    assert 2 <= len(rows) <= 5, f"a stopped morning is {len(rows)} lines: {sent[1]}"
    assert "not ready" in rows[0].lower() or "off" in rows[0].lower(), rows
    assert "kill switch" in sent[1].lower() and "a price looked wrong" in sent[1], sent[1]
