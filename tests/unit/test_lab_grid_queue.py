"""Each find goes to the ladder's waiting list by itself, once (RB-828)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from lab import grid_queue
from lab.grid_finds import Found, Kind
from lab.grid_queue import Candidate


def test_each_find_joins_the_ladders_list_once_with_its_rule_line_bars_stop_and_tries() -> None:
    """A find joins once though sent twice; a lead or refusal never; no tries is refused; the
    list written out and read back is the same list."""
    find = Found(Kind.FIND, (30, 30), "(30, 30) 2 deep and earns on later years")
    where = {"rule": "ema_cross", "line": "VUSA", "timeframe": "daily", "stop": "trail"}
    listed = grid_queue.joined((), find, tries=60, **where)
    listed = grid_queue.joined(listed, find, tries=60, **where)
    assert listed == (Candidate("ema_cross", "VUSA", "daily", "trail", (30, 30), 60),)
    for kind in (Kind.LEAD, Kind.REFUSED):
        assert grid_queue.joined(listed, Found(kind, (20, 20), "no"), tries=60, **where) == listed
    with pytest.raises(ValueError, match="tries"):
        grid_queue.joined((), find, tries=0, **where)
    assert grid_queue.read(grid_queue.text(listed)) == listed
    odd = Found(Kind.FIND, (30, Decimal("0.5")), "decimal")
    mixed = grid_queue.joined(listed, odd, tries=9, **where)
    assert grid_queue.read(grid_queue.text(mixed)) == mixed
