"""simcity: a rehearsed desk is judged by the limits on a holding's pounds and on its open risk."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_simcity import BRIEF, RATES, ROOM, WIDE

from desk import orders, orders_parts2, orders_size, simcity
from desk.orders import Settings


def _broken(root: Path, room: Settings, word: str) -> list[str]:
    """The promises with the word in them that one rehearsed world broke; it lived to its end."""
    world = simcity.live_world(root, BRIEF, room, RATES, 0)
    assert not world.died and not world.stopped and world.held, "the rehearsal bought nothing"
    return [words for words, kept in world.kept.items() if not kept and word in words]


def test_a_rehearsal_whose_gate_forgets_a_limit_breaks_a_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A desk that lets a holding cost twice its room, or its open risk pass the cap, is named by
    the rehearsal from what the desk kept, never from the gate's own word; a sound one is not."""
    for limits, word in ((WIDE, "room"), (ROOM, "open risk")):
        assert _broken(tmp_path / "sound", limits, word) == []
    with monkeypatch.context() as patch:
        for home in (orders, orders_parts2):
            patch.setattr(home, "room", lambda line, room: 2 * orders_size.room(line, room))
        room = _broken(tmp_path / "room", WIDE, "room")
    with monkeypatch.context() as patch:
        patch.setattr(orders, "open_risk_limit", lambda *_: None)
        risk = _broken(tmp_path / "risk", ROOM, "open risk")
    assert (len(room), len(risk)) == (1, 1), f"over its room: {room}; over its open risk: {risk}"
