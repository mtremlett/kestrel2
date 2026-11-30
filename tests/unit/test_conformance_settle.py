"""R-RUNNER-569: a conformance run begins by settling what its own earlier runs left at the
broker: a resting stop of an earlier day is cancelled and recorded, the desk's order beside it is
untouched, and one the broker will not end stops the run before anything is sent."""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_conformance import MON, PRETEND, _run, _world

from desk import book, conformance, conformance_parts, paper
from desk.orders import Refused, Sale

OLD = "20261124-conf3lse1013-SMGB-stop"


def _rest(client: str, number: str, ref: str) -> paper.Resting:
    return paper.Resting(
        "1", number, client, "DU1", "SMGB", "SELL", Decimal(5), "STP", "9", ref, "PreSubmitted",
        Decimal(5), Decimal(100),
    )  # fmt: skip


def _broker(patch: pytest.MonkeyPatch, word: str) -> None:
    """The paper broker holds a conformance stop and a desk order, and answers every cancel the
    run asks with `word` for the stop (7) alone: the desk's order (9) has no word."""
    mine, desk = _rest("223", "7", OLD), _rest("222", "9", "d")
    patch.setattr(paper, "whole", lambda _door: paper.Account((), (mine, desk)))
    patch.setattr(conformance_parts, "paper", SimpleNamespace(dial=lambda _talk: {"7": word}))


def test_an_earlier_runs_resting_stop_is_cancelled_and_recorded_before_the_run_sends(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)
    _broker(monkeypatch, "Cancelled")
    assert _run(tmp_path, MON, "london") == 0
    record = tmp_path / "conformance" / "trades-london-20261116-1005.csv"
    with record.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))[1:]
    assert [row[1] for row in rows[:-1]] == [conformance.LEFT_OVER, *PRETEND]
    assert OLD in rows[0][2]


def test_an_order_the_broker_will_not_end_is_named_and_nothing_is_sent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    _broker(monkeypatch, "Rejected")
    assert _run(tmp_path, MON, "london") == 1
    assert f"{OLD} (Rejected)" in capsys.readouterr().out
    assert not book.fills(tmp_path / "conformance")


def test_settle_never_leaves_its_own_held_line_without_a_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The book holds 33 SMGB with its stop resting: they are SOLD (the sale takes the stop), the
    stop is never cancelled by itself; a sale the gate refuses is said and the stop stays."""
    _broker(monkeypatch, "Cancelled")
    sent: list[object] = []
    monkeypatch.setattr(book, "positions", lambda _root: {"SMGB": 33})
    monkeypatch.setattr(book, "collect", lambda *_: None)

    def send(_root: Path, _broker: object, order: Sale, _room: object) -> SimpleNamespace:
        sent.append(order)
        return SimpleNamespace(order_id=order.order_id, filled=GOT[0])

    GOT = [33]
    monkeypatch.setattr(book, "send", send)
    account = paper.Account((), (_rest("223", "7", OLD),))
    door = paper.Door(223)
    said = conformance.settle(tmp_path, None, door, account, MON.date(), "1005")  # type: ignore[arg-type]
    assert [(o.line.symbol, o.quantity) for o in sent] == [("SMGB", 33)]  # type: ignore[attr-defined]
    assert said == ["20261113-conf8lse1005-SMGB: sold 33 of 33 SMGB"]
    monkeypatch.setattr(book, "send", lambda *_: (_ for _ in ()).throw(Refused("gate says no")))
    said = conformance.settle(tmp_path, None, door, account, MON.date(), "1005")  # type: ignore[arg-type]
    assert said == ["20261113-conf8lse1005-SMGB: not sold, gate says no"]  # held, its stop kept
