"""Conformance steps: the gateway's readiness and the market a broker lists no plain line of."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_conformance import LISTED, MON, _run, _run_soak, _world

from desk import book, conformance, gateway, listing, paper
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


def test_no_run_begins_within_ten_minutes_of_a_desk_round_nor_after_three_runs_of_its_market_that_day(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # his 18 Dec (O467): at most three runs a market a day, never within ten minutes of a round
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", lambda *_, **__: ready)
    root, door = tmp_path / "conformance", paper.Door(conformance.CLIENT)
    root.mkdir()
    near = datetime(2026, 11, 16, 14, 22, tzinfo=UTC)  # London open, the 14:30 round 8 min away
    assert conformance._barred(root, "london", near, door) is not None
    assert conformance._barred(root, "london", near.replace(hour=11), door) is None  # free hour
    for at in ("0905", "1005", "1105"):  # three of London's runs already made today
        (root / f"trades-london-20261116-{at}.csv").write_text("at", encoding="utf-8")
    (root / "trades-us-20261116-1435.csv").write_text("at", encoding="utf-8")
    fourth = conformance._barred(root, "london", near.replace(hour=12), door)
    assert fourth is not None and fourth[0]  # all well: the day's three are done, nothing sent
    assert conformance._barred(root, "us", near.replace(hour=16), door) is None  # its own count


def test_a_died_runs_shares_are_booked_even_when_the_switch_is_on_or_the_days_runs_are_used(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "conformance"
    broker = _world(monkeypatch)
    asked: list[object] = []

    def spy(*args: object) -> tuple[str, ...]:
        asked.append(args)
        return ("NVDA booked from its own run: 486 shares",)

    monkeypatch.setattr(conformance, "booked", spy)
    book.turn(root, book.Switch.ON, MON, "his hand")
    assert _run(tmp_path, MON, "london") == 1
    switched = capsys.readouterr().out
    book.turn(root, book.Switch.OFF, MON, "his hand")
    root.mkdir(parents=True, exist_ok=True)
    for minute in ("0901", "0931", "1001"):
        (root / f"trades-london-{MON:%Y%m%d}-{minute}.csv").write_text("at\n")
    _run(tmp_path, MON, "london")
    used = capsys.readouterr().out
    assert len(asked) == 2, asked
    for answer in (switched, used):
        assert "NVDA booked from its own run: 486 shares" in answer, answer
    assert broker.submitted() == ()
