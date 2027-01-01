"""RB-1146: that no Bank Rate is kept is told once, never again each trading day."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from test_day_standing import BARS, MON, ROOM, TUE, A

from desk import book, day
from desk.broker import Pretend
from desk.orders import Order


def test_that_no_bank_rate_is_kept_is_told_once_and_a_kept_rate_is_told_in_pounds(
    tmp_path: Path,
) -> None:
    told, broker = list[tuple[str, str]](), Pretend(BARS, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Order("o-4", A, 1, *map(Decimal, (50, 1, 45))), ROOM)
    for n in range(3):
        on = TUE + timedelta(days=n)
        day._interest(tmp_path, BARS, on, ROOM, lambda n, w: told.append((n, w)))
    assert len(told) == 1, [name for name, _ in told]
    assert "£" not in told[0][1] and "Bank Rate" in told[0][1]
    told.clear()
    (tmp_path / "bank-rate.txt").write_text("2025-11-03 2.00\n", encoding="utf-8")
    day._interest(tmp_path, BARS, TUE, ROOM, lambda n, w: told.append((n, w)))
    assert len(told) == 1 and "£1.09" in told[0][1]
    (tmp_path / "bank-rate.txt").unlink()  #: a rate once kept and now lost is news again
    day._interest(tmp_path, BARS, TUE, ROOM, lambda n, w: told.append((n, w)))
    assert len(told) == 2 and "£" not in told[1][1]
