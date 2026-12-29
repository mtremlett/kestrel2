"""TRD-10: the buys of a round that expect little more than their costs, told in one message."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from test_day import ARCHIVE, DAYS, FIVE

from desk import book, day
from desk.broker import Pretend


@pytest.mark.parametrize("by_hand", [0, 5])
def test_a_rounds_thin_buys_are_told_in_one_message_naming_each(
    tmp_path: Path, by_hand: int
) -> None:
    """22 and 29 Dec 2026: one London round sent him five THIN messages, then three. A line
    bought by hand is refused its buy at the send, and is not named."""
    on, told = DAYS[21], list[str]()
    before = {k: tuple(b for b in v if b.day < on) for k, v in ARCHIVE.items()}
    broker = Pretend(ARCHIVE, {})
    broker.open(on)
    if by_hand:
        broker.inject("A", by_hand)
    rates = {"GBP": Decimal(1)}
    sent = day.trade(tmp_path, before, broker, FIVE, on, rates, lambda *said: told.append(said[1]))
    bought = [s.order_id for s in sent if s.reason is None and s.filled > 0]
    assert len(bought) > 1, "the round must buy more than one line to show it"
    thin = [words for words in told if "THIN" in words]
    assert len(thin) == 1, f"{len(thin)} messages for one round's thin buys: {thin}"
    assert all(name in thin[0] for name in bought), f"a thin buy is not named: {thin[0]}"
    refused = [s.order_id for s in sent if s.order_id not in bought]
    assert not [name for name in refused if name in thin[0]], f"a refused buy is named: {thin[0]}"
    assert len(book.positions(tmp_path)) == len(bought), "a thin buy is told, never skipped"
