"""The rehearsal's stall scenes (RB-903): each way a paper order stalls, lived through the
desk's own step against one scripted broker built on the paper tests' gateway fake."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import BinaryIO

import pytest
from test_paper import ACCOUNTS, ENDS, FLAT, HELLO, NEXT, _order, _wire
from test_reports import END, LISTED
from test_running import DIP, ID, MON, _desk

from desk import book, listing, paper, rehearse


def scripted(patch: pytest.MonkeyPatch, accepts: str, fills: bool) -> None:
    """The one scripted broker of every stall scene, on the paper tests' own gateway fake: told
    which order it accepts and whether it fills it, it answers every conversation alike."""
    assert not fills, "only the broker that never fills is told yet"
    held, status = _order("41", "BUY MKT", accepts, "Submitted")
    stop = _order("42", "SELL STP 3240.0", f"{accepts}-stop", "PreSubmitted")
    cancelled = [_order(number, "BUY MKT", accepts, "Cancelled", 0)[1] for number in ("41", "42")]
    account = [FLAT, ENDS[0], held, status, *stop, ENDS[1]]

    def dial(talk: Callable[[BinaryIO, paper.Send], object], **_: float | None) -> object:
        asked = talk.__code__.co_names  # a conversation is known by the one it opens
        said = account if talk.__module__ != "desk.reports" else [END]  # no fill is ever told
        said = [("102",)] if "finished" in asked else cancelled if "cancel" in asked else said
        return talk(_wire(HELLO, ACCOUNTS, NEXT, *said), lambda _: None)

    patch.setattr(listing, "read", lambda _, _door: LISTED)  # the listing is its own fake
    patch.setattr(paper, "dial", dial)


def test_an_order_the_broker_accepts_and_never_fills_books_nothing_and_is_told(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, post = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == () and ID in lived.sent
    assert book.fills(tmp_path) == ()
    told = [call.args[0] for call in post.call_args_list]
    assert any(f"{ID}, 0 shares done" in words for words in told), told
