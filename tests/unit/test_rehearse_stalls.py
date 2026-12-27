"""The rehearsal's stall scenes (RB-903): each way a paper order stalls, lived through the
desk's own step against one scripted broker built on the paper tests' gateway fake."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import BinaryIO

import pytest
from test_paper import ACCOUNTS, ENDS, FLAT, HELLO, NEXT, _but, _order, _wire
from test_reports import AAPL, END, LISTED, SOLD
from test_running import DIP, ID, MON, _desk

from desk import book, clearance, listing, paper, rehearse
from desk.broker import Disconnected


def scripted(
    patch: pytest.MonkeyPatch,
    accepts: str,
    fills: bool,
    orphan: tuple[str, int] = ("", 0),
    rejects: str = "",
    then: str = "",
    silent: bool = False,
    holds: str = "",
    held: bool = False,
) -> None:
    """The one scripted broker of every stall scene, on the paper tests' own gateway fake: told
    which order it accepts and whether it fills it, it answers every conversation alike. With
    orphan, an order test's buy of that many shares of that symbol is held, with no
    stop, and told as fills under the order test's own client (the 15 Dec timed-out buy). With
    then, the buy is sent and every later conversation is cut: the link dropped, as dial tells;
    with silent too, the broker answers nothing at all (a timeout) instead. With holds, the buy
    is answered by that warning (code 399) and stands unfilled, as in the account. With held,
    the broker keeps the buy back as PreSubmitted, never working at the market."""
    assert not fills, "only the broker that never fills is told yet"
    word = "PreSubmitted" if held else "Submitted"
    standing, status = _order("41", "BUY MKT", accepts, word)
    stop = _order("42", "SELL STP 3240.0", f"{accepts}-stop", "PreSubmitted")
    cancelled = [_order(number, "BUY MKT", accepts, "Cancelled", 0)[1] for number in ("41", "42")]
    name, count = orphan
    line = _but(_but(FLAT, 4, name), 14, str(count)) if count else FLAT
    sold = _but(_but(_but(SOLD, 4, name), 18, "BOT"), 19, str(count))
    bought = _but(_but(sold, 22, "232"), 26, f"conf-{name}")
    told = [bought, END] if count else [END]
    account = [line, ENDS[0], standing, status, *stop, ENDS[1]]
    news = ("4", "2", "41", "201", rejects, "")  # the buy's refusal, then it is cancelled
    refusal = [news, cancelled[0]]
    if holds:  # the warning, then the order stands as it was
        refusal = [("4", "2", "41", "399", holds, ""), status]
    if rejects:  # nothing of the order stands in the account
        account = [line, ENDS[0], ENDS[1]]

    sent: list[object] = []

    def dial(
        talk: Callable[[BinaryIO, paper.Send], object], *_: float | None, **__: float | None
    ) -> object:
        asked = talk.__code__.co_names  # a conversation is known by the one it opens
        knock = silent and talk.__module__ == "desk.gateway"  # a silent broker still greets
        if (
            then and not knock and (sent or "finished" in asked)
        ):  # once the order is asked after, every talk is cut
            sent.append(1)
            if silent:
                raise TimeoutError(f"no answer from the broker: {then}")
            raise Disconnected(f"the link dropped mid-conversation: {then}")
        said = account if talk.__module__ != "desk.reports" else told
        said = refusal if (rejects or holds) and "_place" in asked else said
        said = [("102",)] if "finished" in asked else cancelled if "cancel" in asked else said
        return talk(_wire(HELLO, ACCOUNTS, NEXT, *said), lambda _: None)

    there = LISTED | (
        {name: replace(LISTED["AAPL"], line=replace(AAPL, symbol=name))} if count else {}
    )
    patch.setattr(listing, "read", lambda _, _door, _within=0: there)  # its own fake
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


def test_an_order_the_broker_rejects_books_nothing_and_tells_him_the_brokers_reason(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, rejects="Order rejected - reason:margin")
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == () and ID in lived.sent
    assert book.fills(tmp_path) == ()
    told = [w for w in lived.told if f"{ID}, 0 shares done" in w]
    assert any("margin" in w for w in told), "\n".join(lived.told)


def test_an_order_the_broker_holds_until_the_open_books_nothing_and_is_told_undone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 Dec: the broker held the desk's order back with its warning; nothing was done."""
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    held = "Warning: your order will not be placed at the exchange until the market opens"
    scripted(monkeypatch, accepts=ID, fills=False, holds=held)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == () and ID in lived.sent
    assert book.fills(tmp_path) == () and not any(lived.booked.values())
    told = [w for w in lived.told if f"{ID}, 0 shares done" in w]
    assert any("still to be done" in w for w in told), "\n".join(lived.told)


def test_the_order_tests_timed_out_buy_is_booked_to_its_own_book_and_the_desk_step_has_no_fault(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """15 Dec: an order test's buy timed out and left 486 shares held, no stop, in no book."""
    root, beside = tmp_path / "desk", tmp_path / clearance.BESIDE
    root.mkdir()
    beside.mkdir()
    desk, _ = _desk(root, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, orphan=("AAPL", 486))
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == ()
    assert book.positions(beside) == {"AAPL": 486}
    assert "AAPL" not in lived.booked


def test_shares_a_timed_out_order_test_left_unbooked_go_to_its_own_book_never_the_desks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """15 Dec: a US order test bought 486 NVDA and timed out before its book was written; no
    stop covers them and no book holds them, and the broker tells that test's own fills."""
    (tmp_path / clearance.BESIDE).mkdir()
    desk, _ = _desk(tmp_path / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, orphan=("NVDA", 486))
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == ()
    assert "NVDA" not in lived.booked
    assert book.positions(tmp_path / clearance.BESIDE) == {"NVDA": 486}
    assert any("NVDA" in words and "486" in words for words in lived.told), "\n".join(lived.told)


def test_an_order_whose_link_drops_after_it_went_books_nothing_and_tells_him_the_link_dropped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, then="the link drops")
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=15))
    assert lived.faults == () and ID in lived.sent
    assert book.fills(tmp_path) == () and not any(lived.booked.values())
    assert any(f"{ID}, 0 shares done (the link dropped" in w for w in lived.told), "\n".join(
        lived.told
    )


def test_an_order_the_broker_then_goes_silent_about_books_nothing_and_tells_him_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, then="the broker goes silent", silent=True)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=15))
    assert ID in lived.sent and lived.steps == 3
    assert [kind.split(":")[0] for _, kind in lived.faults] == ["TimeoutError"] * 3
    assert book.fills(tmp_path) == () and not any(lived.booked.values())
    failed = [w for w in lived.told if w.startswith("A step of the desk failed")]
    assert len(failed) == 1 and "TimeoutError" in failed[0], lived.told


def test_an_order_the_broker_holds_back_books_nothing_and_tells_him_the_brokers_word(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk, _ = _desk(tmp_path, IITU=DIP, AAPL=DIP, SMGB=DIP)
    scripted(monkeypatch, accepts=ID, fills=False, held=True)
    lived = rehearse.lived(desk, MON, MON + timedelta(minutes=5))
    assert lived.faults == () and ID in lived.sent
    assert book.fills(tmp_path) == () and not any(lived.booked.values())
    told = [w for w in lived.told if f"{ID}, 0 shares done" in w]
    assert any("PreSubmitted" in w for w in told), "\n".join(lived.told)
