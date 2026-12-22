"""The order tests' ledger counts the newest faults in a row that gave one reason, and his
hourly line says that count once, so three runs barred alike are one thing told, not three."""

from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import conformance_tape as tape

NINE = datetime(2026, 12, 21, 8, 40, tzinfo=UTC)
NIGHT = datetime(2026, 12, 21, 23, 0, tzinfo=UTC)  # both markets shut: no stall is told
HELD = (
    "CONFORMANCE london NOT BEGUN, nothing sent: the paper account is not quiet: VUSA: an "
    "earlier run's own 1 still held (first settled: 20261218-conf8lse{}-VUSA: sold 0 of 1 VUSA)."
)
CUT = "CONFORMANCE london FAULT, the run stopped: Disconnected: the gateway says 2110."
CLEAN = "CONFORMANCE london: 8 of 8 steps done on SMGB, each recorded beside the pretend broker's."


def _ledger(root: Path, lines: list[str]) -> None:
    with (root / tape.LEDGER).open("w", newline="", encoding="utf-8") as kept:
        out = csv.writer(kept)
        out.writerow(tape.HEAD)
        for n, line in enumerate(lines):
            out.writerow(((NINE + timedelta(minutes=5 * n)).isoformat(), "london", line))


def test_three_runs_barred_alike_are_told_once(
    tmp_path: Path,
) -> None:
    barred = [HELD.format(at) for at in ("0840", "0845", "0853")]

    _ledger(tmp_path, barred)
    said = tape.told(tmp_path, NIGHT)
    assert said.count("3 in a row for the same reason") == 1, said
    assert tape.streaks(tmp_path)["london"].alike == 3
    assert tape.streaks(tmp_path)["us"].alike == 0  # a market with no fault has none alike

    _ledger(tmp_path, [*barred, CUT])  # another reason starts the count again
    assert tape.streaks(tmp_path)["london"].alike == 1
    assert "for the same reason" not in tape.told(tmp_path, NIGHT)

    _ledger(tmp_path, [*barred, CLEAN])  # a clean run ends it; the last fault is still told
    kept = tape.streaks(tmp_path)["london"]
    assert (kept.alike, kept.clean) == (0, 1)
    assert "last fault" in tape.told(tmp_path, NIGHT)
    assert "for the same reason" not in tape.told(tmp_path, NIGHT)
