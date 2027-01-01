"""restop and the five: a holding of theirs is left to its own rule and its first stop."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, restop, venues
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar
from desk.strategy import STRATEGIES


def test_a_buy_of_each_of_the_five_keeps_every_share_and_its_first_stop_as_it_rises(
    tmp_path: Path,
) -> None:
    """Nine shares bought at 10 with a first stop at 9, by each of the five and by one rule that is
    none of them, then closes of 11 and 12.5: the five hold all 9 over a stop still at 9, and the
    other sells its two thirds and has its stop raised."""
    days = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:4]
    rows = (("10", "10"), ("10", "11"), ("11.5", "12.5"), ("12.5", "12.5"))
    bars = [
        Bar(days[i], Decimal(o), Decimal(max(o, c, key=Decimal)), Decimal(o), Decimal(c), 10**7)
        for i, (o, c) in enumerate(rows)
    ]
    room = Settings(Decimal(10_000))
    ended: dict[str, tuple[int, Decimal]] = {}
    for rule in (*sorted(STRATEGIES), "ema_9_21"):
        (root := tmp_path / rule).mkdir()
        line = Line("A", "LSE", "GBP", 1)
        broker = Pretend({line: bars}, {})
        book.record_rates(root, days[0], {"GBP": Decimal(1)})
        broker.open(days[0])
        name = f"d-{rule}-1"
        buy = Order(name, line, 9, Decimal(10), Decimal(1), Decimal(9), session=days[0])
        book.send(root, broker, buy, room)
        restop.move(root, broker, [line], {line: bars[:0]}, room, [], days[0])
        book.collect(root, broker, [line], room)
        for i in (1, 2, 3):
            broker.open(days[i])
            restop.move(root, broker, [line], {line: bars[:i]}, room, [], days[i - 1])
            book.collect(root, broker, [line], room)
        ended[rule] = (book.positions(root)["A"], book.levels(root)[f"{name}-stop"])
    shares, stop = ended.pop("ema_9_21")
    assert shares == 3 and stop > 9, f"a buy outside the five: {shares} held, stop {stop}"
    assert ended == dict.fromkeys(STRATEGIES, (9, Decimal(9))), ended
