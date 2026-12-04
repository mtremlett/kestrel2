"""restop - THE STOP IS SET FROM THE FILL (R-RUNNER-220). A buy is sized on the signal close
and leaves its stop there; once the fill is known the line's stop is moved to the level
under the fill's own price (orders.stop_under; a zoo buy keeps its rule's tighter level
while it is under the fill), so a gap down puts it under the fill and a
gap up keeps it 10% under its own. Every step looks again and moves a stop only once."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

from desk import book
from desk.book_parts import keep
from desk.broker import Restopping
from desk.lines import Line
from desk.orders import is_zoo, stop_under


def _level(
    line: Line, name: str, fills: list[tuple[int, Decimal]], kept: dict[str, Decimal]
) -> Decimal:
    """The level a buy's stop is due: 10% under its fills' mean price, or, for a zoo buy, its
    rule's tighter level kept at the send while that is still under the fill (a gap under it
    falls back to the floor)."""
    paid = sum((q * p for q, p in fills), Decimal(0)) / sum(q for q, _ in fills)
    level = stop_under(line, paid)
    return kept[name] if is_zoo(name) and level < kept.get(name, level) < paid else level


def move(root: Path, broker: Restopping, lines: Iterable[Line]) -> dict[str, Decimal]:
    """Move each held line's resting stop to the level its newest buy's fill is due, and keep
    the level as the desk's own (book.levels) once the broker has it; the lines moved, by
    symbol, with the new level. A level already kept is not sent again, so a step run twice
    moves nothing. The stop moved is the side's of the buy (zoo or desk). A line whose side
    rests no stop of its own (IDTL, 4 Dec: the other side's guarded it) is left to the day's
    list (day._bare), and every other line still moves. Kill switch on: nothing is sent."""
    if book.killed(root) is not None:
        return {}
    kept = book.levels(root)
    named = {line.symbol: line for line in lines}
    paid: dict[str, dict[str, list[tuple[int, Decimal]]]] = {}
    for fill in book.fills(root):
        if fill.quantity > 0:
            paid.setdefault(fill.symbol, {}).setdefault(fill.order_id, []).append(
                (fill.quantity, fill.price)
            )
    due: dict[str, tuple[str, Decimal]] = {}
    for symbol in book.positions(root):
        order_id, fills = list(paid[symbol].items())[-1]
        name = f"{order_id}-stop"
        level = _level(named[symbol], name, fills, kept)
        if kept.get(name) != level:
            due[symbol] = name, level
    sides = [dict(side) for side in broker.sides()] if due else []  #: asked only when due
    moved: dict[str, Decimal] = {}
    for symbol, (name, level) in due.items():
        if symbol in sides[is_zoo(name)]:  #: the buy's own side's stop; never the other's
            broker.restop(symbol, level, *(True,) * is_zoo(name))
            kept[name] = level
            keep(root / book.STOPS, [book.LEVELS, *kept.items()])
            moved[symbol] = level
    return moved
