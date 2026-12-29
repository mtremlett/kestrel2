"""A closed trade's review never claims more than was checked."""

from datetime import timedelta
from pathlib import Path

from test_running import MON
from test_running_say_review import told


def test_a_kept_trades_review_says_cost_and_limits_were_not_checked(tmp_path: Path) -> None:
    friday, unchecked = MON.date() - timedelta(days=3), "cost and other limits not checked"
    kept = told(tmp_path / "kept", friday, 26)
    assert "rules kept" in kept and unchecked in kept, kept
    broken = told(tmp_path / "broken", friday, 30)
    assert "wrong size" in broken and unchecked in broken, broken
    unknown = told(tmp_path / "unknown", friday, None)
    assert "not known" in unknown and unchecked not in unknown, unknown
