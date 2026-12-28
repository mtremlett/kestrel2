"""An intraday machinery test's share is never held overnight for want of its last bar."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import ClassVar
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import (
    bar_rounds,
    book,
    goflat,
    intraday,
    kill,
    placing,
    rounds,
    running,
    running_notes,
    running_parts,
    venues,
    watch,
)
from desk.broker import Pretend
from desk.intraday import Span
from desk.lines import LINES, YARDSTICK
from desk.orders import Sale
from desk.rollup import Candle
from desk.store import Bar


class _Stay:
    """In the market on every bar, and sold before the close, as every day-trading rule."""

    span: ClassVar[Span] = Span.FIVE_MINUTES
    flat: ClassVar[bool] = True

    def step(self, bar: Candle, holding: bool) -> bool:  # noqa: ARG002 - the rule's template
        return True


def test_a_soak_share_is_sold_before_the_close_though_its_last_bar_never_came(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    today, hours = MON.date(), venues.hours("LSE", MON.date())
    monkeypatch.setattr(bar_rounds, "QUOTED", {"VUAG": Decimal("0.0005")})
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_stay": _Stay})
    desk = replace(_desk(tmp_path)[0], zoo=True, rules={"stay": _Stay})
    kill.drill(tmp_path, hours.open)
    broker = Pretend({YARDSTICK: [Bar(today, *(Decimal(40),) * 4, 1)]}, {})
    broker.open(today)
    bar_rounds._intraday(desk, broker, "LSE", hours.open + timedelta(minutes=5), [])  # type: ignore[arg-type]
    bought = {f.order_id.split("-")[1]: f.quantity for f in book.fills(tmp_path)}
    assert bought["zoo_stay"] == 1 and bought["stay"] > 0  # the soak's one, the desk's beside it

    # From here no bar comes; the step's other duties are quiet, and its broker is the pretend one.
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: {})
    monkeypatch.setattr(rounds, "_pending", lambda *a: ["LSE"] if a[3:] else [])
    monkeypatch.setattr(rounds, "_again", lambda *_: {})
    monkeypatch.setattr(goflat, "step", lambda *_, **__: [])
    monkeypatch.setattr(placing, "Paper", lambda *_, **__: broker)
    for name, answer in (("_owed", []), ("_listed", {}), ("_clean", True), ("_paper", broker)):
        monkeypatch.setattr(running, name, Mock(return_value=answer))
    for name in ("_collect", "_stand"):
        monkeypatch.setattr(running, name, Mock())

    def sales(minutes: int) -> list[tuple[str, int]]:
        """What the ledger holds sold after a step this many minutes before the close."""
        now = hours.close - timedelta(minutes=minutes)
        running._work(desk, now, watch.Look(now, (), {}))
        fills = [f for f in book.fills(tmp_path) if f.quantity < 0]
        return [(f.order_id.split("-")[1], f.quantity) for f in fills]

    assert sales(60) == []  # not near the close: its own rule decides
    assert sales(3) == [("zoo_stay", -1)], "the soak's share is held overnight: its bar never came"
    assert sales(1) == [("zoo_stay", -1)]  # sold once
    assert book.positions(tmp_path) == {"VUAG": bought["stay"]}  # the desk's own never touched


def test_a_silent_sale_holds_back_no_other_and_one_its_rule_just_sent_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = venues.hours("LSE", MON.date()).close - timedelta(minutes=3)
    lines = [line for line in LINES if line.venue == "LSE"][:2]
    owed = [Sale(f"20261116-zoo_stay-{x.symbol}-1630S", x, 1) for x in lines]
    monkeypatch.setattr(running_parts, "soak_held", lambda *_: owed)
    broker = Mock(report=Mock(side_effect=TimeoutError("silent")))
    desk = _desk(tmp_path)[0]
    running_parts.sell_soak(desk, broker, now, [])
    said = " ".join(n.words for n in running_notes.notes(tmp_path))
    assert all(f"{sale.order_id}, 0 shares done" in said for sale in owed)
    broker.report.reset_mock()
    running_parts.sell_soak(desk, broker, now, [book.Sent(s.order_id, 0, None) for s in owed])
    broker.report.assert_not_called()
