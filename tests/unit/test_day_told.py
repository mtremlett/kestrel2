"""day_told: the week's blocked signals, told by the rule that stopped them."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NoReturn

from test_day import ARCHIVE, DAYS, FIVE, Door

from desk import day
from desk.broker import Pretend
from desk.orders import Order, Refused, Sale


def test_the_weeks_blocked_signals_are_told_by_the_rule_that_stopped_them(tmp_path: Path) -> None:
    """Five buys stopped at the broker's door in one week are told, rule and count, once, on the
    first trading day of the next."""

    def shut(order: Order | Sale) -> NoReturn:
        raise Refused(f"{order.order_id}: not sent, the account was not checked today")

    door, told = Door(Pretend(ARCHIVE, {})), list[tuple[str, str]]()
    door.place = shut
    monday, rates = date(2025, 2, 10), {"GBP": Decimal(1)}
    for on in (DAYS[21], monday, monday):
        before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
        day.trade(tmp_path, before, door, FIVE, on, rates, tell=lambda *m: told.append(m))
    weekly = {(name, words) for name, words in told if name.startswith("blocked ")}
    assert len(weekly) == 1, f"the week's blocked signals told {len(weekly)} times"
    assert "BROKER 5" in weekly.pop()[1], "the rule and its count are not told"
