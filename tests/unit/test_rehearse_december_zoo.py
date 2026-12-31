"""December's first fault, the zoo's order with no gateway to take it, lived through the step."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import BinaryIO

import pytest
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import book, paper, placing, rehearse, running_notes
from desk.book import Switch
from desk.broker import Report
from desk.orders import Order, Sale

ROUND = timedelta(minutes=5)
ZOO = "20261113-zoo_donchian_fade_chop-IITU"  #: the zoo's one buy on the planted dip


@pytest.mark.parametrize("asked", [True, False], ids=["as-it-is-asked-after", "as-it-is-sent"])
def test_a_zoo_order_the_gateway_cannot_take_is_told_and_goes_at_the_next_round(
    asked: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """1 Dec: the gateway could not be reached when the zoo's order was due. The desk's own order
    has gone; the zoo's costs at most that round, never the kill switch, and is sent once back."""
    desk, _ = _desk(tmp_path / "desk", IITU=DIP)
    desk = replace(desk, zoo=True)
    scripted(monkeypatch, accepts=ID, fills=False, rejects="Order rejected - reason:margin")
    dial, report, place = paper.dial, placing.Paper.report, placing.Paper.place
    shut, went = [False], list[str]()

    def asks(self: placing.Paper, order_id: str) -> Report | None:
        shut[0] = shut[0] or (asked and order_id == ZOO)
        return report(self, order_id)

    def sends(self: placing.Paper, order: Order | Sale) -> Report:
        shut[0] = shut[0] or (not asked and order.order_id == ZOO)
        answer = place(self, order)
        went.append(order.order_id)
        return answer

    def dials(
        talk: Callable[[BinaryIO, paper.Send], object], *wait: float | None, **more: float | None
    ) -> object:
        if shut[0]:
            raise ConnectionRefusedError("the gateway refused")
        return dial(talk, *wait, **more)

    with monkeypatch.context() as down:
        down.setattr(paper, "dial", dials)
        down.setattr(placing.Paper, "report", asks)
        down.setattr(placing.Paper, "place", sends)
        dark = rehearse.lived(desk, MON, MON + ROUND)
    said = "\n".join((*dark.told, *(str(note) for note in running_notes.notes(desk.root))))
    assert shut[0] and ID in went and ZOO not in went, "the gateway was not lost at the zoo's order"
    assert len(dark.lost) == int(asked), dark.faults
    assert ("the gateway refused" if asked else f"{ZOO}: not sent") in said, said
    assert dark.stopped == () and dark.booked == {}
    assert all(state is not Switch.ON for _, state, _ in book.switch(desk.root)), "all trading shut"

    def tries(self: placing.Paper, order: Order | Sale) -> Report:
        went.append(order.order_id)  # before the answer: the scripted broker rejects the zoo's
        return place(self, order)

    monkeypatch.setattr(placing.Paper, "place", tries)
    back = rehearse.lived(desk, MON + ROUND, MON + 2 * ROUND)
    assert back.faults == () and ZOO in went, "the zoo's order was not sent once the gateway was up"

    me = "test_a_zoo_order_the_gateway_cannot_take_is_told_and_goes_at_the_next_round"
    here = f"tests/unit/{Path(__file__).name}::{me}"
    named = {fault.number for fault in rehearse.DECEMBER if fault.scene == here}
    assert named == {1}, "the rehearsals' count does not name this scene for December's first fault"
