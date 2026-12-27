"""restop and the five: a holding of theirs is left to its own rule (RB-539)."""

from dataclasses import astuple
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import book, book_parts, restop, venues
from desk.broker import Fill
from desk.lines import Line
from desk.orders import Sale, Settings
from desk.store import Bar
from desk.strategy import STRATEGIES

DAYS = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:23]
LINE = Line("A", "LSE", "GBP", 1)


def _pass(root: Path, rule: str, patch: pytest.MonkeyPatch) -> tuple[Decimal, list[str]]:
    """Nine shares bought at 10 with a stop at 9, then a close of 12.5: past twice the risk."""
    order = f"d-{rule}-1"
    fills = [Fill("x-1", order, "A", 9, Decimal(10), DAYS[0])]
    book_parts.keep(root / book.LEDGER, [book.COLUMNS, *map(astuple, fills)])
    book_parts.keep(root / book.STOPS, [book.LEVELS, (f"{order}-stop", Decimal(9))])
    broker = Mock()
    broker.sides.return_value = [[("A", 9)], []]
    broker.report.return_value = None
    flat = [Bar(on, *(Decimal(10),) * 4, 10**7) for on in DAYS[:22]]
    up = [*flat, Bar(DAYS[22], Decimal(10), Decimal(13), Decimal(10), Decimal("12.5"), 10**7)]
    sold: list[str] = []

    def sale(_root: Path, _broker: object, order: Sale, *_a: object, **_k: object) -> book.Sent:
        sold.append(order.order_id)
        return book.Sent(order.order_id, order.quantity, None, None)

    patch.setattr(restop.day_send, "_send", sale)
    room = Settings(Decimal(10_000))
    restop.move(root, broker, [LINE], {LINE: up}, room, [], DAYS[22])
    return book.levels(root)[f"{order}-stop"], sold


def test_a_holding_of_the_five_trails_no_stop_and_sells_no_third(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Each of the five keeps the stop it was bought with and all its shares; any other rule's
    holding is trailed and sold in thirds."""
    for rule in (*sorted(STRATEGIES), "rule"):
        (root := tmp_path / rule).mkdir()
        level, sold = _pass(root, rule, monkeypatch)
        if rule == "rule":
            assert level > 9 and len(sold) == 2, (level, sold)
        else:
            assert (level, sold) == (9, []), f"{rule}: stop at {level}, sold {sold}"
