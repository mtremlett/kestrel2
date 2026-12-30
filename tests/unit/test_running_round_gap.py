"""The evening names the longest time the desk went without a round in market hours (O2)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import gateway, running, watch


def test_the_evening_names_the_longest_gap_between_the_days_rounds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Rounds each half hour from 08:00, none between 11:00 and 13:00, the last at 21:00."""
    desk, post = _desk(tmp_path)
    look = watch.Look(MON, (), {}, owed={})
    monkeypatch.setattr(watch, "look", Mock(return_value=look))
    monkeypatch.setattr(running, "_work", Mock())
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    at, last = MON.replace(hour=8, minute=0), MON.replace(hour=21, minute=0)
    hole = MON.replace(hour=11, minute=0), MON.replace(hour=13, minute=0)
    while at <= last:
        if not hole[0] < at < hole[1]:
            running.step(desk, at)
        at += timedelta(minutes=30)
    running.step(desk, MON.replace(hour=21, minute=10))
    told = [str(c.args[0]) for c in post.call_args_list]
    gaps = [text for text in told if "gap between rounds" in text.lower()]
    assert gaps, told
    assert all(word in gaps[-1] for word in ("120 min", "11:00", "13:00")), gaps[-1]
