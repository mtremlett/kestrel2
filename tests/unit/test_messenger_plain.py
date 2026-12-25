"""A fill told on his phone in plain words: never an order's raw id (rule 13, his 23 Dec)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, messenger
from desk.broker import Fill


def test_a_fill_whose_order_names_no_rule_is_told_in_plain_words_without_its_order_id(
    tmp_path: Path,
) -> None:
    """A fill under an id no rule reads is told by time, line, side, shares and price alone."""
    book._record(tmp_path, [Fill("E9", "a-sale", "ISF", -1, Decimal(8), date(2026, 11, 30))])
    at = datetime(2026, 11, 30, 14, 30, tzinfo=UTC)
    (told,) = messenger.fills(tmp_path, at, Mock(side_effect=range(1, 9)))
    assert "a-sale" not in told.text and "order" not in told.text, told.text
    assert told.text == "14:30 UK · ISF · SELL · 1 share · 8"
