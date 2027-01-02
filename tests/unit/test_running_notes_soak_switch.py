"""The intraday soak has a paper switch of its own, apart from the daily zoo's."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

from desk import command, intraday


def test_the_soaks_own_switch_runs_the_intraday_strategies_with_the_daily_zoo_off(
    tmp_path: Path,
) -> None:
    root = tmp_path / "desk"
    root.mkdir()
    off = command._desk(root, Mock(), tmp_path)
    assert not off.zoo and not set(intraday.ZOO_RULES) & set(off.rules)
    (root / "intraday-soak-on-paper").write_text("", encoding="utf-8")
    on = command._desk(root, Mock(), tmp_path)
    assert set(intraday.ZOO_RULES) <= set(on.rules)
    assert set(off.rules) <= set(on.rules) and not on.zoo
