"""The order tests' one ledger says when a run last finished clean, in either market."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import conformance_tape as tape

FRI = datetime(2026, 12, 18, 16, 20, tzinfo=UTC)
DONE = "CONFORMANCE {}: {} steps done on {}, each recorded beside the pretend broker's."
FAILED = (
    DONE.format("london", "8 of 9", "VUSA")
    + " FAILED: a limit that cannot fill, cancelled and seen gone. Its fault: FAILED, its cancel"
    " named ()."
)
PART = DONE.format("london", "5 of 8", "SMGB") + tape.PART.format("SMGB", "the stop triggered")
BARRED = tape.BARRED.format("london") + "the paper account is not quiet: VUSA: 1 still held"
SHUT = tape.NOTHING.format("london", "London is shut")
STOPPED = tape.RUN_STOPPED.format("us") + "Disconnected: the gateway says 2157"
CLEAN = DONE.format("us", "9 of 9", "AAPL")


def test_the_ledger_says_when_an_order_test_last_finished_clean_and_a_failed_one_never_counts(
    tmp_path: Path,
) -> None:
    """Fri 18 Dec 16:20 London's order test failed at its limit's cancel and left its file behind
    as a clean one does. The ledger knows which is which: a run that failed, tried only part,
    was barred, did nothing or was stopped is never a clean run; the newest clean one is, in
    either market, and a fault after it does not take it away."""

    def row(at: datetime, market: str, line: str) -> None:
        tape.soak(tmp_path, market, lambda: at, lambda *_: (True, line))

    assert tape.last_clean(tmp_path) is None, "no ledger read as a clean run"
    for minutes, line in enumerate((FAILED, PART, BARRED, SHUT)):
        row(FRI + timedelta(minutes=5 * minutes), "london", line)
    assert tape.last_clean(tmp_path) is None, "a failed, part or barred run read as clean"
    clean_at = FRI + timedelta(minutes=30)
    row(clean_at, "us", CLEAN)
    row(clean_at + timedelta(minutes=5), "us", STOPPED)
    row(clean_at + timedelta(minutes=10), "london", FAILED)
    assert tape.last_clean(tmp_path) == clean_at
    assert tape.streaks(tmp_path)["us"].clean == 0, "the ledger's own count was changed"
