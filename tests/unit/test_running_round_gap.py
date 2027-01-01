"""The evening names the longest time the desk went without a round in market hours (O2)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import gateway, messenger, running, watch

READY = gateway.Known(gateway.State.READY, "ready")


def test_the_evening_names_the_longest_gap_between_the_days_rounds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Rounds every five minutes from 08:05, none from 11:00 to 13:00, the last at 21:00."""
    desk, post = _desk(tmp_path)
    look = watch.Look(MON, (), {}, owed={})
    monkeypatch.setattr(watch, "look", Mock(return_value=look))
    monkeypatch.setattr(running, "_work", Mock())
    monkeypatch.setattr(gateway, "known", Mock(return_value=READY))
    at, last = MON.replace(hour=8, minute=5), MON.replace(hour=21, minute=0)
    hole = MON.replace(hour=11, minute=0), MON.replace(hour=13, minute=0)
    while at <= last:
        if not hole[0] < at < hole[1]:
            running.step(desk, at)
        at += timedelta(minutes=5)
    running.step(desk, MON.replace(hour=21, minute=10))
    told = [str(c.args[0]) for c in post.call_args_list]
    gaps = [text for text in told if "gap between rounds" in text.lower()]
    assert gaps, told
    assert all(word in gaps[-1] for word in ("120 min", "11:00", "13:00")), gaps[-1]


@pytest.mark.parametrize(
    ("before", "first", "last", "said"),
    [
        (True, 10, 20, "120 min, 08:00 to 10:00"),  # a late first round
        (True, 9, 18, "180 min, 18:00 to 21:00"),  # an early last one
        (True, None, None, "780 min, 08:00 to 21:00"),  # no round all day
        (False, 15, 20, "60 min, "),  # the record began at 15:00: nothing is known before it
        (False, None, None, "not known, no round kept"),
    ],
)
def test_the_gap_runs_from_the_london_open_to_the_new_york_close(
    tmp_path: Path, before: bool, first: int | None, last: int | None, said: str
) -> None:
    """A round an hour from first to last, with or without a round kept on an earlier day."""
    if before:
        messenger.rounded(tmp_path, MON - timedelta(days=3))
    for hour in range(first or 0, (last or -1) + 1):
        messenger.rounded(tmp_path, MON.replace(hour=hour, minute=0))
    post = Mock(return_value=1)
    told = messenger.evening(tmp_path, MON.replace(hour=21, minute=5), READY, post)
    assert told and f"Longest gap between rounds: {said}" in told.text
    assert (said in post.call_args_list[0].args[0]) == (before or first is not None)


def test_a_step_that_failed_is_no_round(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The day's work raised, or the gateway was not ready: neither is kept as a round."""
    desk, _ = _desk(tmp_path)
    monkeypatch.setattr(watch, "look", Mock(return_value=watch.Look(MON, (), {}, owed={})))
    kept = Mock()
    monkeypatch.setattr(messenger, "rounded", kept)
    monkeypatch.setattr(running, "_work", Mock(side_effect=OSError("no broker")))
    monkeypatch.setattr(gateway, "known", Mock(return_value=READY))
    with pytest.raises(OSError, match="no broker"):
        running.step(desk, MON)
    shut = gateway.Known(gateway.State.HIS, "not ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=shut))
    running.step(desk, MON)
    kept.assert_not_called()
    monkeypatch.setattr(gateway, "known", Mock(return_value=READY))
    monkeypatch.setattr(running, "_work", Mock())
    running.step(desk, MON)
    kept.assert_called_once_with(desk.root, MON)
