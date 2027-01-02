"""A closed trade's review never claims more than was checked."""

from datetime import timedelta
from pathlib import Path

import pytest
from test_running import MON
from test_running_say_review import told, unhurried

patient = pytest.fixture(autouse=True)(unhurried)


def test_a_kept_trades_review_says_cost_and_limits_were_not_checked(tmp_path: Path) -> None:
    thursday, unchecked = MON.date() - timedelta(days=4), "not checked: the sale's cost, room"
    kept = told(tmp_path / "kept", thursday, 26)
    assert "rules kept" in kept and unchecked in kept, kept
    broken = told(tmp_path / "broken", thursday, 30)
    assert "wrong size" in broken and unchecked in broken, broken
    unknown = told(tmp_path / "unknown", thursday, None)
    assert "not known" in unknown and unchecked not in unknown, unknown
