"""Each market is owed two clean order tests a day, and never more than three begun (RB-1115)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from test_conformance_roll_call import DAY, _ran

from desk import conformance_tape as tape


def test_a_day_of_one_clean_order_test_is_owed_a_second_and_two_end_it(tmp_path: Path) -> None:
    one, failed = tmp_path / "one", tmp_path / "failed"
    later = DAY + timedelta(hours=2)
    _ran(one, DAY)
    assert tape.made(one, "london", later)[0] == "", "one clean run is not the day's two"
    _ran(one, later)
    why, clean = tape.made(one, "london", later + timedelta(hours=1))
    assert why and clean, "two clean runs end the day"
    _ran(failed, DAY, " FAILED: a sale.")
    _ran(failed, later)
    assert tape.made(failed, "london", later + timedelta(hours=1))[0] == "", "a third try is left"
    _ran(failed, later + timedelta(hours=1), " FAILED: a sale.")
    why, clean = tape.made(failed, "london", later + timedelta(hours=2))
    assert "3 runs are made today, 1 clean" in why and not clean, why
