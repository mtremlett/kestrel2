"""The rehearsal's stall scenes (RB-903): each way a paper order stalls, lived through the
desk's own step against one scripted broker built on the paper tests' gateway fake."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import BinaryIO

import pytest
from test_paper import ACCOUNTS, ENDS, FLAT, HELLO, NEXT, _but, _order, _wire
from test_reports import END, LISTED, SOLD
from test_running import DIP, ID, MON, _desk

from desk import book, clearance, listing, paper, rehearse


def scripted(patch: pytest.MonkeyPatch, accepts: str, fills: bool, unbooked: int = 0) -> None:
    """The one scripted broker of every stall scene, on the paper tests' own gateway fake: told
    which order it accepts and whether it fills it, it answers every conversation alike. With
    unbooked, an order test's buy of that many AAPL shares is held, with no stop, and told as
    fills under the order test's own client (the 15 Dec timed-out buy)."""
    assert not fills, "only the broker that never fills is told yet"
    held, status = _order("41", "BUY MKT", accepts, "Submitted")
    stop = _order("42", "SELL STP 3240.0", f"{accepts}-stop", "PreSubmitted")
    cancelled = [_order(number, "BUY MKT", accepts, "Cancelled", 0)[1] for number in ("41", "42")]
    line = _but(FLAT, 14, str(unbooked)) if unbooked else FLAT
    bought = _but(_but(_but(_but(SOLD, 18, "BOT"), 19, str(unbooked)), 22, "232"), 26, "conf-AAPL")
    told = [bought, END] if unbooked else [END]
    account = [line, ENDS[0], held, status, *stop, ENDS[1]]

    def dial(talk: Callable[[BinaryIO, paper.Send], object], **_: float | None) -> object:
        asked = talk.__code__.co_names  # a conversation is known by the one it opens
        said = account if talk.__module__ != "desk.reports" else told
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


def test_the_order_tests_timed_out_buy_is_booked_to_its_own_book_and_the_desk_step_has_no_fault(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """15 Dec: an order test's buy timed out and left 486 shares held, no stop, in no book."""
    root, beside = tmp_path / "desk", tmp_path / clearance.BESIDE
    root.mkdir()
    beside.mkdir()
    desk, _ = _desk(root, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, unbooked=486)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == ()
    assert book.positions(beside) == {"AAPL": 486}
    assert "AAPL" not in lived.booked
