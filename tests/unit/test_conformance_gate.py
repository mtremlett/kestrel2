"""Conformance steps: the gateway's readiness and the market a broker lists no plain line of."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_conformance import LISTED, MON, _run, _run_soak, _world

from desk import book, listing, paper
from desk.listing import Unlisted


def test_nothing_is_sent_unless_the_gateway_is_ready_the_switch_off_and_the_account_quiet(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "conformance"
    broker = _world(monkeypatch, found=("AAPL: the broker holds 5, the desk's book 0",))
    assert _run(tmp_path, MON, "london") == 1
    for desk in (root, tmp_path / "desk"):  # its own kill switch, and the desk's
        book.turn(desk, book.Switch.ON, MON, "his hand")
        assert _run(tmp_path, MON, "london") == 1
        book.turn(desk, book.Switch.OFF, MON, "his hand")
    monkeypatch.setattr(paper, "dial", lambda _talk: (_ for _ in ()).throw(ConnectionRefusedError))
    assert _run(tmp_path, MON, "london") == 1
    quiet, killed, desks, closed = capsys.readouterr().out.splitlines()
    assert (
        "NOT BEGUN, nothing sent: the paper account is not quiet: AAPL: the broker holds 5" in quiet
    )
    assert [
        "NOT BEGUN, nothing sent: the kill switch is on" in said for said in (killed, desks)
    ] == [True] * 2
    assert "NOT BEGUN, nothing sent: " in closed and "its port is closed" in closed
    assert (broker.submitted(), list(root.glob("trades-*"))) == ((), [])


def test_a_market_the_broker_lists_no_plain_line_of_is_still_a_fault_never_nothing_done(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)
    gone = {
        k: Unlisted(v.line, "no contract") if k in ("ISF", "VUAG") else v for k, v in LISTED.items()
    }
    monkeypatch.setattr(listing, "read", lambda _lines, _door: gone)
    with pytest.raises(ValueError, match="no plain line"):
        _run_soak(tmp_path, MON, "london")
    assert "FAULT, the run stopped" in "".join(
        x.read_text(encoding="utf-8") for x in (tmp_path / "conformance").iterdir() if x.is_file()
    )
