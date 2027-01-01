"""A SimCity night whose worlds were last lived under another dealing is judged by no stranger."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from desk import simcity_night
from desk.simcity_night import Finding, Night, Past

PARTIAL = "book not the broker's, PARTIAL"
OURS, OTHERS = "range(40, 80)", "range(0, 40)"
NOW = datetime(2026, 12, 31, 23, 0, tzinfo=UTC)


def _lived(root: Path, count: int) -> Night:
    """Tonight's night of worlds 40 to 79, its one row counted so many days, dealt the new way."""
    rows = {PARTIAL: Finding(count, 49, {49 + n: 1 for n in range(count)})}
    none = Decimal(0)
    made = Night(NOW, 40, 1, {None: 0}, 0, 0, 0, none, none, (), {}, (), (), {}, rows)
    return simcity_night.ended(root, NOW, simcity_night.past(root), made, OURS, "new")


def test_worlds_last_lived_under_another_dealing_are_judged_beside_no_other_worlds(
    tmp_path: Path,
) -> None:
    """31 Dec 2026: worlds 40-79 were red for rising above worlds 0-39, the only night of the
    new dealing. Their own next night under it still judges them."""
    ours = Past("2026-12-28", 40, "GREEN", {PARTIAL: 6}, OURS, (), {PARTIAL: {}}, (), "old")
    others = Past(
        "2026-12-30", 40, "GREEN", {PARTIAL: 1}, OTHERS, (), {PARTIAL: {19: 1}}, (), "new"
    )
    simcity_night.keep(tmp_path, [ours, others])
    first = _lived(tmp_path, 4)
    assert first.alarms == (), "red for other worlds' counts"
    assert first.green
    assert "2026-12-28" in " ".join(first.died), "not told that no count of theirs was judged"
    again = _lived(tmp_path, 4)
    assert again.alarms == (), "the same worlds lived the same are no rise"
    assert _lived(tmp_path, 8).alarms == (f"DOUBLED: {PARTIAL} (was 4, now 8, first world 49)",)
    simcity_night.keep(tmp_path, [others])
    assert _lived(tmp_path, 4).alarms, "worlds never lived before are red as they are today"
