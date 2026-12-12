"""A sale booked twice with the broker flat (8 Dec, MSTR; pattern 20)."""

from __future__ import annotations

from pathlib import Path

from test_day import DAYS, _short_z

from desk import halt
from desk.halt import Blocker


def test_a_sale_booked_twice_with_the_broker_flat_is_named_and_its_record_withheld(
    tmp_path: Path,
) -> None:
    """One execution booked twice, the broker flat: reckon sees no difference, only the ledger's own
    short (day.short) names the line and withholds the record's profit; nothing is bought back."""
    broker, record = _short_z(tmp_path, twice=True)
    listed = [b for b in halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD] if b.order_id == "Z"]
    assert len(listed) == 1 and "one booked twice" in listed[0].reason
    assert (record.profit, "Z" in record.mismatches) == (None, True)
    assert not [o for o in broker.submitted() if "-Z" in o], "bought back with the account flat"
