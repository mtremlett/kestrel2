"""day_told: the week's blocked signals, told by the rule that stopped them."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import NoReturn
from unittest.mock import Mock

import pytest
from test_day import ARCHIVE, DAYS, FIVE, Door

from desk import day, day_told, goflat, messenger
from desk.broker import Pretend
from desk.orders import Order, Refused, Sale, Settings


def test_the_weeks_blocked_signals_are_told_by_the_rule_that_stopped_them(tmp_path: Path) -> None:
    """Five buys stopped at the broker's door in one week are told, rule and count, once, on the
    first trading day of the next."""

    def shut(order: Order | Sale) -> NoReturn:
        raise Refused(f"{order.order_id}: not sent, the account was not checked today")

    door, post = Door(Pretend(ARCHIVE, {})), Mock(return_value=1)
    tell = partial(messenger.send, tmp_path, datetime(2025, 2, 10, 9, tzinfo=UTC), post=post)
    door.place = shut
    monday, rates = date(2025, 2, 10), {"GBP": Decimal(1)}

    def say(name: str, words: str) -> None:
        tell(name, words)

    for on in (DAYS[21], monday, monday):
        before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
        day.trade(tmp_path, before, door, FIVE, on, rates, tell=say)
    weekly = [c.args[0] for c in post.call_args_list if c.args[0].startswith("BLOCKED ")]
    assert len(weekly) == 1, f"the week's blocked signals told {len(weekly)} times"
    assert "BROKER 5 (" in weekly[0], "the rule and its count are not told"


def test_a_book_a_quarter_below_its_high_raises_go_flat_and_a_fifth_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    told: list[tuple[str, str]] = []
    room, day_ = Settings(Decimal(100_000)), date(2026, 12, 24)
    monkeypatch.setattr(day_told, "standing", lambda *_: SimpleNamespace(fall=Decimal(20_000)))
    day_told._peak_fall(tmp_path, day_, room, lambda n, w: told.append((n, w)))
    assert not (tmp_path / goflat.FLAG).exists()
    monkeypatch.setattr(day_told, "standing", lambda *_: SimpleNamespace(fall=Decimal(25_000)))
    day_told._peak_fall(tmp_path, day_, room, lambda n, w: told.append((n, w)))
    assert (tmp_path / goflat.FLAG).exists()
    assert any("WHOLE-BOOK SALE" in w for _, w in told)
