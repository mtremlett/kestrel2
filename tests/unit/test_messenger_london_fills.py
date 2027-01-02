"""London fills found at one look reach him as one line, each still told once."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import book, messenger
from desk.broker import Fill

DAY = date(2026, 11, 30)
AT = datetime(2026, 11, 30, 8, 5, tzinfo=UTC)


def _book(root: Path, number: str, symbol: str, shares: int, price: str) -> None:
    order = f"20261130-ma_cross-{symbol}"
    book._record(root, [Fill(number, order, symbol, shares, Decimal(price), DAY)])


def test_london_fills_found_together_are_one_message_of_one_line(tmp_path: Path) -> None:
    post = Mock(side_effect=range(1, 9))
    _book(tmp_path, "E1", "VUSA", 2, "80.5")
    _book(tmp_path, "E2", "ISF", 3, "8.12")
    _book(tmp_path, "E3", "VUAG", -4, "95.25")
    (one,) = messenger.fills(tmp_path, AT, post)
    assert "\n" not in one.text and post.call_count == 1
    for part in ("VUSA · ma_cross · BUY · 2 shares · 80.5", "ISF", "VUAG", "SELL", "95.25"):
        assert part in one.text
    messenger.fills(tmp_path, AT + timedelta(minutes=5), post)
    assert post.call_count == 1
    _book(tmp_path, "E4", "ISF", 1, "8.2")
    messenger.fills(tmp_path, AT + timedelta(minutes=10), post)
    last = str(post.call_args_list[-1])
    assert post.call_count == 2 and "8.2" in last and "VUSA" not in last


def test_a_line_the_door_did_not_take_keeps_its_fills_and_new_york_is_told_apart(
    tmp_path: Path,
) -> None:
    post = Mock(side_effect=[messenger.Undelivered("down"), 1, 2, 3])
    _book(tmp_path, "E1", "VUSA", 2, "80.5")
    _book(tmp_path, "E2", "ISF", 3, "8.12")
    with pytest.raises(messenger.Undelivered):
        messenger.fills(tmp_path, AT, post)
    _book(tmp_path, "E3", "AAPL", 1, "200")
    _book(tmp_path, "E4", "MU", 1, "90")
    told = messenger.fills(tmp_path, AT + timedelta(minutes=5), post)
    assert [d.name for d in told] == ["fill E1 E2", "fill E3", "fill E4"]
