"""December's gateway faults, lived through the desk's own step on the stall scenes' broker."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

import pytest
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import paper, placing, rehearse


def test_a_gateway_shut_three_hours_then_a_refused_cancel_and_a_stray_stop_are_told_by_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """5 Dec: no gateway for three hours, then a cancel refused. 7 Dec: a stop for 26 shares of a
    line the book holds none of, and the morning's check not ready."""
    desk, _ = _desk(tmp_path / "desk", IITU=DIP)

    def shut(*_: object, **__: object) -> object:
        raise ConnectionRefusedError("the gateway refused")

    with monkeypatch.context() as down:
        down.setattr(paper, "dial", shut)
        dark = rehearse.lived(desk, MON - timedelta(hours=3), MON)
    assert (dark.steps, dark.faults, dark.sent) == (36, (), ())
    told = "\n".join(dark.told)
    assert "NOT ready" in told and "Gateway does not answer" in told, told

    def refuse(_broker: placing.Paper, working: Mapping[str, str]) -> dict[str, str]:
        raise placing.NotCancelled("its cancel refused: Submitted", refused=[*working.values()])

    scripted(monkeypatch, accepts=ID, fills=False)
    monkeypatch.setattr(placing.Paper, "_cancelled", refuse)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    told = "\n".join(lived.told)
    assert lived.faults == () and "IITU NOT left" in told and "cancel refused" in told, told
    assert "stop resting at the broker is for 26, the desk's book 0" in told, told

    me = "test_a_gateway_shut_three_hours_then_a_refused_cancel_and_a_stray_stop_are_told_by_name"
    here = f"tests/unit/{Path(__file__).name}::{me}"
    named = {fault.number for fault in rehearse.DECEMBER if fault.scene == here}
    assert named == {4, 5}, "the rehearsals' count does not name this scene for both faults"
