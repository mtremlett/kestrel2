"""One market's round that fails holds back no other market's."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import OPEN, _desk

from desk import gateway, rounds, running, watch
from desk.bars_parts import StoreWait


def test_one_markets_failed_round_leaves_the_other_markets_made_and_a_lost_link_ends_the_step(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, asked = _desk(tmp_path)[0], list[str]()
    fault: list[Exception] = [StoreWait("database is locked")]

    def round_(_desk: object, _broker: object, venue: str, *_: object, **__: object) -> None:
        asked.append(venue)
        if venue == "LSE":
            raise fault[0]

    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(watch, "look", Mock(return_value=watch.Look(OPEN, (), {})))
    monkeypatch.setattr(rounds, "_pending", Mock(return_value=["LSE", "NYSE"]))
    monkeypatch.setattr(rounds, "_again", Mock(return_value={}))
    monkeypatch.setattr(rounds, "_round", round_)
    monkeypatch.setattr(running, "_owed", Mock(return_value=[]))
    monkeypatch.setattr(running, "_listed", Mock(return_value={}))
    for duty in ("_collect", "_stand"):
        monkeypatch.setattr(running, duty, Mock())
    monkeypatch.setattr(running, "_clean", Mock(return_value=True))

    with pytest.raises(StoreWait, match="locked"):  # the failed round is still told as a fault
        running.step(desk, OPEN)
    assert asked == ["LSE", "NYSE"], "New York's round was not made: London's had failed"

    asked.clear()
    fault[0] = TimeoutError("the broker is silent")
    with pytest.raises(TimeoutError, match="silent"):
        running.step(desk, OPEN)
    assert asked == ["LSE"], "a second round was begun with the broker's link lost"
