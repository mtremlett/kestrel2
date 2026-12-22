"""His hourly line of the order tests names each of today's orders that ended unfilled with none
of the broker's words kept, so a stall nobody can explain reaches him the hour it happens."""

from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import conformance_tape as tape
from desk import order_times, paper

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)  #: the Monday VUSA's sale went unfilled, unsaid


def test_his_hourly_names_todays_order_test_orders_that_ended_unfilled_with_no_words_of_the_broker(
    tmp_path: Path,
) -> None:
    """21 Dec 2026: VUSA's sale was accepted and never filled at 08:45 and nothing kept said why;
    the check that names such an order was built and nothing asked it. Of today's orders only
    the one unfilled with no words kept is named; a filled one, one whose words are kept and an
    earlier day's are not."""
    with (tmp_path / tape.LEDGER).open("w", newline="", encoding="utf-8") as kept:
        csv.writer(kept).writerow(tape.HEAD)
    plain = tape.told(tmp_path, NOW)
    minute = timedelta(minutes=1)
    for order_id, at, events, words in (
        ("20261218-conf8lse0845-VUSA", NOW - 15 * minute, ("sent", "cancelled"), ()),
        ("20261218-conf8lse0853-VUSA", NOW - 7 * minute, ("sent", "cancelled"), ("Cancelled",)),
        ("20261217-conf8lse0845-VUSA", NOW - timedelta(days=3), ("sent", "cancelled"), ()),
        ("20261218-conf2lse0850-ISF", NOW - 10 * minute, ("sent", "fill"), ()),
    ):
        stamps = iter(at + timedelta(seconds=s) for s in range(9))
        times = order_times.Times(stamps.__next__, paper.DESK)
        for event in events:
            times.note(event, "5" if event == "fill" else "")
        times.words.update({word: at.isoformat() for word in words})
        times.keep(tmp_path, order_id)

    said = tape.told(tmp_path, NOW)
    assert "20261218-conf8lse0845-VUSA" in said, f"an unexplained stall today went unsaid: {said}"
    for accounted in ("conf8lse0853", "20261217-conf8lse0845", "conf2lse0850"):
        assert accounted not in said, f"an order accounted for, or another day's, named: {said}"
    assert tape.told(tmp_path, NOW + timedelta(days=1)) == plain, "a day with none reads as now"
