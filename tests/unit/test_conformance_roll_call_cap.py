"""His hourly never says no order test was begun while the day's three runs are made (RB-632)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from desk import conformance
from desk import conformance_tape as tape

DAY = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)  #: a Tuesday, London's roll call


def _begin(root: Path, runs: int) -> None:
    for n in range(runs):  #: runs begun, each died before its first step
        (root / f"trades-london-{DAY + timedelta(minutes=20 * n):%Y%m%d-%H%M}.csv").write_text(
            "at\n"
        )


def test_three_runs_made_today_that_left_no_step_raise_no_fault_of_none_begun(
    tmp_path: Path,
) -> None:
    """22 Dec 13:03 he was told 'no UK run begun for 243 minutes' while the job itself said
    'nothing done, 3 runs are made today': the alarm read the ledger's last begun step, never
    the day's cap. A day whose runs are all made is owed no other, and is said as such."""
    before = DAY - timedelta(days=1)
    tape._kept(tmp_path, before, "london", conformance.DONE.format("london", 8, 8, "ISF", "t"))
    _begin(tmp_path, tape.RUNS_A_DAY)
    told = tape.told(tmp_path, DAY.replace(hour=13, minute=3))
    assert "London run begun" not in told and "no UK run begun" not in told, told
    assert f"{tape.RUNS_A_DAY} runs are made today" in told, told


def test_a_market_owed_a_run_and_given_none_is_still_told_as_a_fault(tmp_path: Path) -> None:
    """The other side: one run begun is under the cap, so none-begun still reads nowhere falsely."""
    _begin(tmp_path, 0)
    told = tape.told(tmp_path, DAY.replace(hour=13, minute=3))
    assert "run begun for" in told and "runs are made today" not in told, told
