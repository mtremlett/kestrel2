"""The order tests' one ledger reads a line proven by clean runs only."""

from __future__ import annotations

from datetime import UTC, datetime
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
    """A line is proven by a clean run only: never a failed, part, barred, shut or stopped one."""
    assert tape.lines_proven(tmp_path, FRI) == set(), "no ledger read as a clean run"
    for line in (FAILED, PART, BARRED, SHUT, STOPPED):
        tape.soak(tmp_path, "london", lambda: FRI, lambda *_, said=line: (True, said))
    assert tape.lines_proven(tmp_path, FRI) == set(), "a run that was not clean proved a line"
    tape.soak(tmp_path, "us", lambda: FRI, lambda *_: (True, CLEAN))
    assert tape.lines_proven(tmp_path, FRI) == {"AAPL"}
