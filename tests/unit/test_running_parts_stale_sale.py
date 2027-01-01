"""The soak's sale before the close goes on a stale price all the same, and the record says so once
by its name with the price's age (root-blocker row 888)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_running import MON, _desk

from desk import (
    bar_rounds,
    book,
    day_send,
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
from desk.bars import Five, writing
from desk.broker import Pretend
from desk.lines import LINES, YARDSTICK
from desk.orders import Order, Sale, Settings
from desk.store import Bar

FIVE, FORTY = timedelta(minutes=5), Decimal(40)
NOW = venues.hours("LSE", MON.date()).close - timedelta(minutes=5)
SALE = f"{MON:%Y%m%d}-zoo_stay-VUAG-"


def _step(home: Path, monkeypatch: pytest.MonkeyPatch, old: int, steps: int = 1) -> list[str]:
    """The desk's own steps five minutes before the close, one soak share held and its newest
    five-minute bar ended `old` minutes ago: every word on the record that gives a price's age."""
    root, hot, today = home / "desk", home / "live.db", MON.date()
    desk = replace(_desk(root)[0], hot=hot, zoo=True)
    kill.drill(root, venues.hours("LSE", today).open)
    broker = Pretend({YARDSTICK: [Bar(today, *(FORTY,) * 4, 1)]}, {})
    broker.open(today)
    with writing(hot) as store:
        start = NOW - timedelta(minutes=old) - FIVE
        store.five(YARDSTICK, [Five(start, FORTY, FORTY, FORTY, FORTY, 1)])
    buy = Order(f"{SALE}0805B", YARDSTICK, 1, FORTY, Decimal(1), FORTY - 4, session=today)
    assert book.send(root, broker, buy, Settings(Decimal(10_000))).filled == 1
    monkeypatch.setattr(placing, "Paper", lambda *_, **__: broker)
    monkeypatch.setattr(running, "_paper", lambda *_: broker)
    for _ in range(steps):
        running._work(desk, NOW, watch.Look(NOW, (), {}))
    sold = [f.quantity for f in book.fills(root) if f.quantity < 0]
    assert sold == [-1] and not book.positions(root), "the soak's share was not sold, once"
    return [f"{n.what}: {n.words}" for n in running_notes.notes(root) if "min old" in n.words]


def test_the_soaks_sale_before_the_close_on_a_stale_price_is_told_once_with_its_age(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The step's other duties are quiet; the soak's sale and its telling are the desk's own."""
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_stay": object})
    monkeypatch.setattr(bar_rounds, "_rules", lambda *_: {})
    monkeypatch.setattr(rounds, "_pending", lambda *_: [])
    monkeypatch.setattr(rounds, "_again", lambda *_: {})
    monkeypatch.setattr(goflat, "step", lambda *_, **__: [])
    for name, answer in (("_owed", []), ("_listed", {}), ("_clean", True)):
        monkeypatch.setattr(running, name, Mock(return_value=answer))
    for name in ("_collect", "_stand"):
        monkeypatch.setattr(running, name, Mock())

    assert _step(tmp_path / "fresh", monkeypatch, 5) == []
    with monkeypatch.context() as broken:  #: the telling fails: the sale has gone all the same
        broken.setattr(bar_rounds, "_live", lambda *_: date.fromisoformat("no store"))
        assert _step(tmp_path / "untold", monkeypatch, 25) == []
    said = _step(tmp_path / "stale", monkeypatch, 25, steps=2)
    assert len(said) == 1, f"a sale on a price 25 min old was told {len(said)} times: {said}"
    assert SALE in said[0] and "the price of VUAG is 25 min old" in said[0], said
    assert said[0].startswith("zoo counts stale-sale "), "a machinery test's goes on the record"


def test_a_soak_sale_sent_again_is_told_and_only_once_the_last_sale_has_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The broker has an answer for each id, its first order ended unfilled: each goes again."""
    desk = replace(_desk(tmp_path / "desk")[0], hot=tmp_path / "live.db")
    lines = [line for line in LINES if line.venue == "LSE"][:2]
    start, told_by_then = NOW - 6 * FIVE, list[int]()
    with writing(desk.hot) as store:
        for line in lines:
            store.five(line, [Five(start, FORTY, FORTY, FORTY, FORTY, 1)])

    def stale() -> list[str]:
        return [n.what for n in running_notes.notes(desk.root) if "min old" in n.words]

    def again(_root: Path, _broker: object, sale: Sale, *_: object, **__: object) -> book.Sent:
        told_by_then.append(len(stale()))
        gone = replace(sale, order_id=f"{sale.order_id}-r1")
        return book.Sent(gone.order_id, 1, None, sale=gone)

    owed = [Sale(f"{MON:%Y%m%d}-zoo_stay-{x.symbol}-1630S", x, 1) for x in lines]
    monkeypatch.setattr(running_parts, "soak_held", lambda *_: owed)
    monkeypatch.setattr(day_send, "_send", again)
    running_parts.sell_soak(desk, Mock(), NOW, [])
    assert told_by_then == [0, 0], "a sale waited on the telling of another"
    assert stale() == [f"zoo counts stale-sale {s.order_id}-r1" for s in owed]
