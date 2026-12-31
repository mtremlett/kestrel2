"""The day's one send counts the orders the desk really sent (order_times.csv), so the eleventh
inside a minute waits for a later step (root-blocker row 789; canon B1)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

from desk import book, day_send, order_times
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import Line
from desk.orders import Order, Settings
from desk.risk import Standing
from desk.store import Bar


def _ago(now: datetime, seconds: int) -> datetime:
    return now - timedelta(seconds=seconds)


def _went(root: Path, seconds: int, orders: int = 10) -> None:
    """The desk's own record of orders sent to the paper account, the newest `seconds` ago."""
    now = datetime.now(UTC)
    for n in range(orders):
        times = order_times.Times(partial(_ago, now, seconds + n), 222)
        times.sent(str(n))
        times.keep(root, f"20251107-rsi2-T{n}")


def test_the_eleventh_order_inside_a_minute_waits_for_a_later_step_by_the_days_own_send(
    tmp_path: Path,
) -> None:
    line, mon = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
    fifty, top, low = map(Decimal, (50, 51, 49))
    room, calm = Settings(Decimal(10_000)), Standing(Decimal(0), Decimal(0), 0)
    buy = Order("20251107-rsi2-A", line, 10, *map(Decimal, (50, 1, 45)), session=mon)

    def sent(case: str, seconds: int, orders: int) -> tuple[book.Sent, tuple[str, ...]]:
        """What became of the buy, and what reached the broker."""
        (root := tmp_path / case).mkdir()
        _went(root, seconds, orders)
        broker = Pretend({line: (Bar(mon, fifty, top, low, top, 10**7),)}, {})
        broker.open(mon)
        answer = day_send._send(root, broker, buy, room, None, calm, None, {}, (), Decimal(10**9))
        return answer, broker.submitted()

    held, reached = sent("ten in the minute", 1, 10)
    assert reached == (), f"the eleventh order in a minute went: {held}"
    assert held.filled == 0 and held.blocker is Blocker.CARRIED, held
    assert "10 orders in a minute; may go " in (held.reason or ""), held
    for case, seconds, orders in (
        ("nine in the minute", 1, 9),
        ("ten before it", 61, 10),
        ("no record", 1, 0),
    ):
        assert sent(case, seconds, orders)[0].filled == 10, case
    (torn := tmp_path / "torn").mkdir()
    (torn / order_times.TIMES).write_text("order_id,event,at,shares\no-1,sent,no,\n", "utf-8")
    answer = day_send._send(torn, Pretend({}, {}), buy, room, None, calm)
    assert answer.blocker is Blocker.CARRIED and "cannot be counted" in (answer.reason or "")
