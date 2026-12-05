"""restop - THE STOP IS SET FROM THE FILL (R-RUNNER-220). A buy is sized on the signal close
and leaves its stop there; once the fill is known the line's stop is moved to the level
under the fill's own price (orders.stop_under), so a gap down puts it under the fill and a
gap up keeps it 10% under its own. Every step looks again and moves a stop only once."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book
from desk.book_parts import keep
from desk.broker import Restopping
from desk.lines import Line
from desk.orders import Sale, Settings, atr, is_zoo, stop_under
from desk.store import Bar

TRAIL_WINDOW, TRAIL_ATRS = 22, 3  #: the chandelier: the highest high since entry, 3 ATR(22) under


def chandelier(line: Line, bars: Sequence[Bar], entry: date) -> Decimal | None:
    """THE DESK STOP'S TRAIL (money-stop-ratchet): the highest daily high after the entry day less
    3 x the desk's one ATR(22); None for a line short of the bars its ATR needs, or whose trail
    is not under the last close (a stop there would sell the holding at once)."""
    held = [b.high for b in bars if b.day > entry]
    if len(bars) <= TRAIL_WINDOW or not held:
        return None
    trail = max(held) - TRAIL_ATRS * atr(line, bars, TRAIL_WINDOW)
    return trail if trail < bars[-1].close else None


def _level(name: str, line: Line, fill: Decimal, kept: Decimal | None) -> Decimal:
    """The level a buy's stop is due: 10% under its fill, or, for a zoo buy, the tighter level its
    rule kept that is still under the fill: a zoo rule's stop is never loosened to the floor."""
    level = stop_under(line, fill)
    return kept if is_zoo(name) and kept is not None and level < kept < fill else level


def _target(
    name: str, was: Decimal | None, level: Decimal, trail: Decimal | None, fresh: bool, raised: bool
) -> Decimal | None:
    """The level a stop is to move to, or None. A desk buy's stop ratchets: it moves up to the
    trail when that is higher than the stop resting, never down; only a buy newer than the bars
    (its fill's own step) may still be set down to the level under its fill. A stop once raised
    to the trail (`raised`) is never lowered, with or without bars to judge it by."""
    if is_zoo(name) or trail is None:
        return None if was == level or (raised and was is not None and level < was) else level
    level = max(level, trail)
    if raised:
        return level if was is not None and level > was else None
    return level if was is None or (level > was or (fresh and level != was)) else None


def _newest(root: Path) -> dict[str, tuple[str, int, Decimal, date]]:
    """Each held line's newest buy: its order id, its shares, their mean fill price, its day."""
    paid: dict[str, dict[str, list[tuple[int, Decimal]]]] = {}
    entered: dict[str, date] = {}
    for fill in book.fills(root):
        if fill.quantity > 0:
            paid.setdefault(fill.symbol, {}).setdefault(fill.order_id, []).append(
                (fill.quantity, fill.price)
            )
            entered.setdefault(fill.order_id, fill.day)
    newest = {}
    for symbol in book.positions(root):
        order_id, fills = list(paid[symbol].items())[-1]
        shares = sum(quantity for quantity, _ in fills)
        at = sum((q * p for q, p in fills), Decimal(0)) / shares
        newest[symbol] = order_id, shares, at, entered[order_id]
    return newest


def _due(
    root: Path,
    kept: dict[str, Decimal],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
) -> dict[str, tuple[str, Decimal, bool]]:
    """Each held line's newest buy's stop, the level it is due if it is to move, and whether
    that level is the trail (a stop raised to it is marked `<id>-trail`, never lowered)."""
    due: dict[str, tuple[str, Decimal, bool]] = {}
    for symbol, (order_id, _, at, entered) in _newest(root).items():
        was = kept.get(name := f"{order_id}-stop")
        line = named[symbol]
        seen = bars.get(line, ())
        trail = chandelier(line, seen, entered)
        fresh = not seen or entered >= seen[-1].day
        under = _level(name, line, at, was)
        if (
            level := _target(name, was, under, trail, fresh, f"{order_id}-trail" in kept)
        ) is not None:
            due[symbol] = name, level, trail is not None and level == trail and level > under
    return due


def move(
    root: Path,
    broker: Restopping,
    lines: Iterable[Line],
    bars: Mapping[Line, Sequence[Bar]] | None = None,
) -> dict[str, Decimal]:
    """Move each held line's resting stop to the level its newest buy's fill is due, and keep
    the level as the desk's own (book.levels) once the broker has it; the lines moved, by
    symbol, with the new level. A level already kept is not sent again, so a step run twice
    moves nothing. The stop moved is the side's of the buy (zoo or desk). A line whose side
    rests no stop of its own (IDTL, 4 Dec: the other side's guarded it) is left to the day's
    list (day._bare), and every other line still moves. A desk buy's stop also ratchets to the
    chandelier of the `bars` given (never lower than the stop resting). Kill switch on: nothing
    is sent."""
    if book.killed(root) is not None:
        return {}
    kept = book.levels(root)
    due = _due(root, kept, {line.symbol: line for line in lines}, bars or {})
    sides = [dict(side) for side in broker.sides()] if due else []  #: asked only when due
    moved: dict[str, Decimal] = {}
    for symbol, (name, level, trailed) in due.items():
        if symbol in sides[is_zoo(name)]:  #: the buy's own side's stop; never the other's
            _rest(root, broker, kept, (symbol, name, level), trailed)
            moved[symbol] = level
    return moved


def _rest(
    root: Path,
    broker: Restopping,
    kept: dict[str, Decimal],
    stop: tuple[str, str, Decimal],
    raised: bool,
) -> None:
    """Move a side's stop to level and keep it; `raised` marks it as a level never lowered."""
    symbol, name, level = stop
    broker.restop(symbol, level, *(True,) * is_zoo(name))
    kept[name] = level
    if raised:
        kept[name.replace("-stop", "-trail")] = level
    keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def take(
    root: Path,
    broker: Restopping,
    lines: Iterable[Line],
    bars: Mapping[Line, Sequence[Bar]],
    settings: Settings,
    today: date,
) -> dict[str, int]:
    """EACH DESK HOLDING TAKES ITS PROFIT IN THIRDS (money-take-profit-thirds): R is the buy's
    price less the stop first rested under it (stop_under, the level `move` sets from the fill).
    A close at +1R sells a third of the buy's shares (`<buy>-tp1`) and lifts the rest's stop to the
    buy price; +2R sells a third more (`<buy>-tp2`); the last third leaves by its rule or its
    stop. Each third is sold once (its id is in the book's fills); a stop is never lowered. The
    zoo's buys are not taken. The shares sold, by symbol. Kill switch on: nothing is sent."""
    if book.killed(root) is not None:
        return {}
    named = {line.symbol: line for line in lines}
    done = {f.order_id for f in book.fills(root) if f.quantity < 0}
    sold: dict[str, int] = {}
    for symbol, (order_id, shares, at, _) in _newest(root).items():
        line, seen = named[symbol], bars.get(named[symbol], ())
        if is_zoo(order_id) or not seen:
            continue
        risk = at - stop_under(line, at)
        for step in (1, 2):
            sale_id = f"{order_id}-tp{step}"
            if seen[-1].close < at + step * risk or sale_id in done:
                continue
            held = book.positions(root)[symbol]
            sale = Sale(sale_id, line, min(shares // 3, held), session=today)
            answer = book.send(root, broker, sale, settings)
            sold[symbol] = sold.get(symbol, 0) + answer.filled
            if step == 1 and answer.filled:
                name, kept = f"{order_id}-stop", book.levels(root)
                _rest(root, broker, kept, (symbol, name, max(at, kept.get(name, at))), True)
    return sold
