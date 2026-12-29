"""The crash watch when London's daily prices are not readied."""

from __future__ import annotations

from itertools import count
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_watch import ONE, SPY, _at, _daily, _trade

from desk import halt, keeper, watch
from desk.lines import YARDSTICK


def test_new_york_is_watched_while_londons_prices_are_not_readied(tmp_path: Path) -> None:
    """The price door then gives New York's lines alone. Once London is shut New York's index line
    is the market: it is read, and a crash there halts buying. While London trades its market must
    be read, so a look without it is still refused."""
    daily = {line: kept for line, kept in _daily(us=True).items() if line.venue == "US"}
    assert YARDSTICK not in daily
    root, hot, post = tmp_path / "desk", tmp_path / keeper.HOT, Mock(side_effect=count(1))
    root.mkdir()
    _trade(tmp_path, SPY, {"14:55": 100, "16:50": 95})
    _trade(tmp_path, ONE, {"14:55": 100, "16:50": 100})
    with pytest.raises(ValueError, match="no look at 2025-11-12 15:00"):
        watch.look(root, hot, daily, _at("15:00"), post)
    seen = watch.look(root, hot, daily, _at("17:00"), post)
    assert {fall.line for fall in seen.falls} == {SPY, ONE}
    (called,) = halt.in_force(root)
    assert called.by == watch.WATCH and "SPY" in called.why
