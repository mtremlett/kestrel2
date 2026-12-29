"""stop_cost - WHAT EACH PAPER STOP SALE COST AGAINST THE PRICE IT SHOULD HAVE GOT (RB-794).

A stop sells by itself at the broker, so no fill moment is kept and `slippage` leaves it out. It
needs none: it should have got its own kept level, or the first saved price of its day where that
is lower and the shares were bought on an earlier day, as the rehearsal broker fills it. One that
cost over the A-GATE's limit times the table's charge for a stop is named. A sale with no saved
price, no kept level or no recorded buy waits and is never called good. The machinery test's sales
(the zoo's and the incubation's) are counted apart from the desk's own. It only tells.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, book, keeper
from desk.bars_read import NeverHeld
from desk.broker import Fill
from desk.lines import TRADED, Line
from desk.orders import Leg, leg_of
from lab import slippage

OWN, TEST = "the desk's own", "the machinery test's"


def _opened(path: Path, line: Line, day: date) -> Decimal | None:
    """The first saved price of the line's day in UTC; None while none is saved."""
    midnight = datetime.combine(day, time(), UTC)
    try:
        held = bars.five(path, line, midnight, midnight + timedelta(days=1))
    except (NeverHeld, FileNotFoundError):  # nothing saved: the caller counts the sale as waiting
        return None
    return held[0].open if held else None


def _stop_sales(fills: tuple[Fill, ...]) -> list[Fill]:
    """Each stop's sale of a day as one fill, its parts at their mean price by shares."""
    parts: dict[tuple[str, date], list[Fill]] = defaultdict(list)
    for fill in fills:
        if leg_of(fill.order_id, fill.quantity) is Leg.STOP:
            parts[fill.order_id, fill.day].append(fill)
    sales = []
    for own in parts.values():
        shares = sum(f.quantity for f in own)
        price = sum((f.price * f.quantity for f in own), Decimal(0)) / shares
        sales.append(replace(own[0], quantity=shares, price=price))
    return sales


def told(home: Path) -> list[str]:
    """A line for each stop sold dear, then the desk's own count and the machinery test's."""
    root, path = home / "desk", home / keeper.HOT
    fills, levels = book.fills(root), book.levels(root)
    by_symbol = {line.symbol: line for line in TRADED}
    bought: dict[str, date] = {}
    for fill in fills:
        if fill.quantity > 0:
            bought[fill.order_id] = min(fill.day, bought.get(fill.order_id, fill.day))
    measured: dict[str, list[tuple[Decimal, Decimal]]] = {OWN: [], TEST: []}
    waiting = {OWN: 0, TEST: 0}
    named = []
    for sale in _stop_sales(fills):
        whose = OWN if book.side_of(sale.order_id) is book.Side.DESK else TEST
        line = by_symbol[sale.symbol]
        level = levels.get(sale.order_id)
        buy_day = bought.get(sale.order_id.removesuffix("-stop"))
        opened = _opened(path, line, sale.day)
        if level is None or buy_day is None or opened is None:
            waiting[whose] += 1
            continue
        target = min(level, opened) if buy_day < sale.day else level
        cost, table = slippage.slip(sale, target), slippage.charge(line, sale)
        measured[whose].append((cost, table))
        if cost > slippage.G2_COST_LIMIT * table:
            named.append(
                f"stop sold dear: order {sale.order_id}, {sale.symbol} at {sale.price} on "
                f"{sale.day} against {target}, cost {cost:.4%} table {table:.4%}"
            )
    for whose, pairs in measured.items():
        mean = "mean cost not known"
        if pairs:
            cost = sum((c for c, _ in pairs), Decimal(0)) / len(pairs)
            table = sum((t for _, t in pairs), Decimal(0)) / len(pairs)
            mean = f"mean cost {cost:.4%} table {table:.4%}"
        named.append(
            f"stop sales, {whose}: {len(pairs)} measured, {mean}, {waiting[whose]} waiting"
        )
    return named
