"""The intraday soak's line counts its closed trades and names what is left from an earlier day."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON
from test_running_say_soak import DAILY, FIRST, KEPT, OTHER, POOL, SECOND, SOLD, _fill, _told

from desk import book, intraday, running_reviews


def test_the_soaks_line_counts_its_closed_trades_and_names_a_share_left_from_an_earlier_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(intraday, "zoo_lines", lambda: POOL)
    trips = [_fill(FIRST, SOLD, 1 if n % 2 else -1, n) for n in range(1, 5)]
    (told,) = _told(tmp_path / "two", trips, (19, 21))
    assert "trades closed: 2" in told and "all flat" in told, told
    assert "stamp duty £" in told and "not evidence" in told.lower() and len(told) < 200, told
    assert not _told(tmp_path / "open", trips, (10,))
    daily = _fill(DAILY, OTHER, 1, 9)
    assert not _told(tmp_path / "daily", [daily], (19,))

    left = replace(_fill(SECOND, KEPT, 1, 5), day=MON.date() - timedelta(days=3))
    root, post = tmp_path / "left", Mock(return_value=1)
    root.mkdir()
    book._record(root, [left])
    running_reviews.soak_day(root, MON.replace(hour=10, minute=0), post)
    running_reviews.soak_day(root, MON.replace(hour=19, minute=0) - timedelta(days=2), post)
    assert not post.call_args_list, "told while its market trades, or on a day it is shut"
    running_reviews.soak_day(root, MON.replace(hour=19, minute=0), post)
    running_reviews.soak_day(root, MON.replace(hour=21, minute=0), post)
    said = [str(c.args[0]) for c in post.call_args_list]
    assert len(said) == 1, f"the share left was told {len(said)} times, not once"
    assert KEPT in said[0] and SECOND in said[0] and "flat" not in said[0].lower(), said[0]
