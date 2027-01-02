"""book: no side's buy is let past the one door with an input of the gate missing (root-blocker
rows 789 and 888; canon B1)."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import Mock

from test_day_send_untold import AGE, GIVEN, MON, NAMED, A

from desk import book, conformance_parts, day_send
from desk.broker import Pretend
from desk.halt import Blocker, Stopped
from desk.orders import Order, Settings
from desk.store import Bar

SAID = {**NAMED, "aged": "how old its price is"}  #: each input, and the words it is missed by
DESK = Path(book.__file__).parent
FIFTY, OLD = Decimal(50), (3 * AGE[1], AGE[1])
ROOM = Settings(Decimal(10_000))


def _broker() -> Pretend:
    broker = Pretend({A: (Bar(MON, FIFTY, FIFTY + 1, FIFTY - 1, FIFTY, 10**7),)}, {})
    broker.open(MON)
    return broker


def _buy(name: str, aged: tuple[timedelta, timedelta] | None = AGE) -> Order:
    return Order(f"20251107-{name}-A", A, 1, FIFTY, Decimal(1), Decimal(45), session=MON, aged=aged)


def _tested(root: Path, name: str, aged: tuple[timedelta, timedelta] | None) -> tuple[str, int]:
    """One of the order test's buys by its own send, at a broker that is not the pretend one: the
    refusal, or nothing, and how many orders reached the broker."""
    root.mkdir()
    pretend = _broker()
    account = Mock(wraps=pretend)  #: answers as the pretend broker, and is not one
    side = conformance_parts.Side(root, account, lambda: (), Mock())
    try:
        conformance_parts._send(side, _buy(name, aged))
    except Stopped as refused:
        return str(refused), len(pretend.submitted())
    return "", len(pretend.submitted())


def test_book_refuses_any_sides_buy_that_leaves_an_input_out(tmp_path: Path) -> None:
    #: the day's one send: the desk's own, the zoo's, an incubating rule's and a ticket's alike
    for name in ("rsi2", "zoo_x", "inc_x", "inc_board x"):
        for left in ("", *SAID):
            root, broker = tmp_path / f"{name}-{left}", _broker()
            root.mkdir()
            told: dict[str, Any] = GIVEN | ({left: None} if left in GIVEN else {})
            order = _buy(name, None if left == "aged" else AGE)
            sent = day_send._send(root, broker, order, ROOM, None, **told)
            if not left:
                assert sent.filled == 1, f"{name}: every input given, and not bought: {sent}"
                continue
            assert broker.submitted() == (), f"{name}: bought though not told {SAID[left]}"
            assert sent.blocker is Blocker.GATE, sent
            words = f"{order.order_id}: not sent, the gate was not given {SAID[left]}"
            assert sent.reason == words, sent

    #: the order test's buys, in its own book: its price's age is asked, by name
    for name in ("conf1lse0800", "zoo_conf4us1500", "conf3lse0800", "conf6lse0800"):
        said, reached = _tested(tmp_path / f"{name}-no-age", name, None)
        assert reached == 0, f"{name}: bought though nothing said {SAID['aged']}"
        assert said.endswith(f"the gate was not given {SAID['aged']}"), said
        said, reached = _tested(tmp_path / f"{name}-old", name, OLD)
        assert reached == 0 and "min old, over 2 bars" in said, said
        assert _tested(tmp_path / f"{name}-told", name, AGE) == ("", 1), name

    #: no other caller goes round the day's send: these alone ask the one door themselves
    asks = re.compile(r"book\.send[(,]|= book\.send\b|desk\.book import .*\bsend\b")
    code = (*DESK.rglob("*.py"), *(DESK.parent / "lab").rglob("*.py"))
    callers = {p.stem for p in code if asks.search(p.read_text(encoding="utf-8"))}
    assert callers == {"day_send", "conformance_parts", "drills", "kill", "goflat"}, callers

    #: a drill's buy of made-up shares, at the pretend broker, is asked nothing, as today
    (tmp_path / "drill").mkdir()
    drill = replace(_buy("rsi2", None), order_id="drill-held")
    assert book.send(tmp_path / "drill", _broker(), drill, ROOM).filled == 1
