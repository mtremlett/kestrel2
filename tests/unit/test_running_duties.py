"""A store fault in a round made again or an intraday round holds back no later duty."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import OPEN, _desk

from desk import bar_rounds, book, day, gateway, rounds, running, watch
from desk.bars_parts import StoreWait


@pytest.mark.parametrize("where", ["a round made again", "an intraday round"])
def test_a_store_fault_in_a_round_made_again_or_an_intraday_round_leaves_every_later_duty_made(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, where: str
) -> None:
    desk, done = _desk(tmp_path)[0], list[str]()
    on = OPEN.date() - timedelta(days=3)

    def round_(_d: object, _b: object, venue: str, _now: object, *_: object, **__: object) -> None:
        done.append(f"again {venue}")
        if where == "a round made again" and venue == "LSE":
            raise StoreWait("database is locked")

    def intraday(_d: object, _b: object, venue: str, *_: object) -> None:
        done.append(f"intraday {venue}")
        if where == "an intraday round" and venue == "LSE":
            raise StoreWait("database is locked")

    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(watch, "look", Mock(return_value=watch.Look(OPEN, (), {})))
    monkeypatch.setattr(rounds, "_pending", Mock(side_effect=[[], ["LSE", "NYSE"]]))
    monkeypatch.setattr(rounds, "_again", Mock(return_value={"LSE": ["ISF"], "NYSE": ["AAPL"]}))
    monkeypatch.setattr(rounds, "_round", round_)
    monkeypatch.setattr(bar_rounds, "_rules", Mock(return_value={"a rule": object()}))
    monkeypatch.setattr(bar_rounds, "_intraday", intraday)
    monkeypatch.setattr(running, "_owed", Mock(return_value=[on]))
    monkeypatch.setattr(running, "_listed", Mock(return_value={}))
    for duty in ("_collect", "_stand"):
        monkeypatch.setattr(running, duty, Mock())
    monkeypatch.setattr(running, "_clean", Mock(return_value=True))
    monkeypatch.setattr(book, "record_rates", Mock())
    monkeypatch.setattr(day, "publish", Mock(side_effect=lambda *_: done.append("record")))

    with pytest.raises(StoreWait, match="locked"):  # the failed round is still the step's error
        running.step(desk, OPEN)
    assert done == [
        "again LSE",
        "again NYSE",
        "intraday LSE",
        "intraday NYSE",
        "record",
    ], f"after a store fault in {where}, a later duty was skipped: only {done} were made"
