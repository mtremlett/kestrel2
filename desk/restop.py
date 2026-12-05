"""restop - THE STOP IS SET FROM THE FILL (R-RUNNER-220). A buy is sized on the signal close
and leaves its stop there; once the fill is known the line's stop is moved to the level
under the fill's own price (orders.stop_under), so a gap down puts it under the fill and a
gap up keeps it 10% under its own. Every step looks again and moves a stop only once."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book
from desk.book_parts import keep
from desk.broker import Restopping
from desk.lines import Line
from desk.orders import Refused, Sale, Settings, atr, is_zoo, stop_under
from desk.store import Bar

TRAIL_WINDOW, TRAIL_ATRS = 22, 3  #: the chandelier: the highest high since entry, 3 ATR(22) under
#: money-take-profit-thirds: a third of a desk buy sells at each of these many R over its buy price
DESK_SIDE = 0  #: Broker.sides lists the desk's stops first, the zoo's second
THIRDS = (("tp1", 1), ("tp2", 2))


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
    """Each held line's newest buy: its order id, shares, the mean price paid, the day in."""
    paid: dict[str, dict[str, list[tuple[int, Decimal]]]] = {}
    entered: dict[str, date] = {}
    for fill in book.fills(root):
        if fill.quantity > 0:
            paid.setdefault(fill.symbol, {}).setdefault(fill.order_id, []).append(
                (fill.quantity, fill.price)
            )
            entered.setdefault(fill.order_id, fill.day)
    newest: dict[str, tuple[str, int, Decimal, date]] = {}
    for symbol in book.positions(root):
        order_id, fills = list(paid[symbol].items())[-1]
        shares = sum(quantity for quantity, _ in fills)
        at = sum((q * p for q, p in fills), Decimal(0)) / shares
        newest[symbol] = order_id, shares, at, entered[order_id]
    return newest


def _due(
    kept: dict[str, Decimal],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
    held: Mapping[str, tuple[str, int, Decimal, date]],
) -> dict[str, tuple[str, Decimal, bool]]:
    """Each held line's newest buy's stop, the level it is due if it is to move, and whether
    that level is the trail (a stop raised to it is marked `<id>-trail`, never lowered)."""
    due: dict[str, tuple[str, Decimal, bool]] = {}
    for symbol, (order_id, _, at, entered) in held.items():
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


def _sold(root: Path) -> dict[str, int]:
    """The shares each sale id has sold; a sale sent again as `<id>-r1` (pattern 25) or for what
    a part fill left as `<id>-p<sold>` counts as its own id's."""
    sold: dict[str, int] = {}
    for fill in book.fills(root):
        if fill.quantity < 0:
            base = re.sub(r"(-r1|-p\d+)+$", "", fill.order_id)
            sold[base] = sold.get(base, 0) - fill.quantity
    return sold


def _risks(
    root: Path, kept: dict[str, Decimal], held: Mapping[str, tuple[str, int, Decimal, date]]
) -> None:
    """Keep each desk buy's R once, before its stop first moves: its buy price less the first stop
    the desk rested for it (`<id>-risk`, in the book's levels: the one home of the first stop)."""
    new = {
        f"{order_id}-risk": at - first
        for order_id, _, at, _ in held.values()
        if book.kind(order_id) == "desk"
        and f"{order_id}-risk" not in kept
        and f"{order_id}-trail" not in kept  #: its stop has moved: no longer the first one rested
        and (first := kept.get(f"{order_id}-stop")) is not None
        and first < at
    }
    if new:
        kept.update(new)
        keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def _breakeven(
    root: Path,
    broker: Restopping,
    kept: dict[str, Decimal],
    symbol: str,
    order_id: str,
    at: Decimal,
    third: int,
) -> None:
    """Once a buy's first third is sold, its desk-side stop is raised to the buy price and marked
    `<id>-trail`, so it is never lowered."""
    name = f"{order_id}-stop"
    if (
        _sold(root).get(f"{order_id}-tp1", 0) >= third
        and kept.get(name, at) < at
        and symbol in dict(broker.sides()[DESK_SIDE])
    ):
        broker.restop(symbol, at)
        kept[name] = kept[f"{order_id}-trail"] = at
        keep(root / book.STOPS, [book.LEVELS, *kept.items()])


def _profits(
    root: Path,
    broker: Restopping,
    held: Mapping[str, tuple[str, int, Decimal, date]],
    named: Mapping[str, Line],
    bars: Mapping[Line, Sequence[Bar]],
    settings: Settings,
    refused: list[str],
    day: date | None,
) -> None:
    """money-take-profit-thirds: a desk buy sells a third at +1R and another at +2R over its buy
    price (R: the buy price less the first stop the desk rested, kept as `<id>-risk` the first
    time the buy is seen), each sale once by its id; once the first third is sold the rest's stop
    is raised to the buy price, marked `<id>-trail` so it is never lowered. A sale the send path
    refuses is told in `refused` and tried again next step; no other line waits for it."""
    kept = book.levels(root)
    for symbol, (order_id, shares, at, entered) in held.items():
        #: a market sale fills in the session `day`: it is judged by the closes before it
        closed = [bar for bar in bars.get(named[symbol], ()) if day is None or bar.day < day]
        if book.kind(order_id) != "desk" or not closed or closed[-1].day < entered:
            continue
        if (risk := kept.get(f"{order_id}-risk")) is None:
            refused.append(f"{order_id}: no first stop to measure R by: no profit taken")
            continue
        third = shares // 3
        for suffix, times in THIRDS:
            sale_id = f"{order_id}-{suffix}"
            done = _sold(root).get(sale_id, 0)
            if done >= third or closed[-1].close < at + times * risk or third == 0:
                continue
            sending = sale_id if done == 0 else f"{sale_id}-p{done}"
            try:
                sent = book.send(
                    root, broker, Sale(sending, named[symbol], third - done, day), settings
                )
                if sent.filled < third - done:
                    refused.append(
                        f"{sale_id}: sold {sent.filled} of {third - done}: {sent.reason}"
                    )
            except Refused as stopped:  #: Stopped too: this line only
                refused.append(str(stopped))
                break
        _breakeven(root, broker, kept, symbol, order_id, at, third)


def move(
    root: Path,
    broker: Restopping,
    lines: Iterable[Line],
    bars: Mapping[Line, Sequence[Bar]] | None = None,
    settings: Settings | None = None,
    refused: list[str] | None = None,
    day: date | None = None,
) -> dict[str, Decimal]:
    """Move each held line's resting stop to the level its newest buy's fill is due, and keep
    the level as the desk's own (book.levels) once the broker has it; the lines moved, by
    symbol, with the new level. A level already kept is not sent again, so a step run twice
    moves nothing. The stop moved is the side's of the buy (zoo or desk). A line whose side
    rests no stop of its own (IDTL, 4 Dec: the other side's guarded it) is left to the day's
    list (day._bare), and every other line still moves. A desk buy's stop also ratchets to the
    chandelier of the `bars` given (never lower than the stop resting). Given the `settings`
    too (and a `refused` list, to tell each refused sale in), a desk buy also takes its profit in
    thirds (_profits), its sales in the session `day`.
    Kill switch on: nothing is sent."""
    if book.killed(root) is not None:
        return {}
    kept = book.levels(root)
    named, held = {line.symbol: line for line in lines}, _newest(root)
    due = _due(kept, named, bars or {}, held)
    sides = [dict(side) for side in broker.sides()] if due else []  #: asked only when due
    moved: dict[str, Decimal] = {}
    for symbol, (name, level, trailed) in due.items():
        if symbol in sides[is_zoo(name)]:  #: the buy's own side's stop; never the other's
            broker.restop(symbol, level, *(True,) * is_zoo(name))
            kept[name] = level
            if trailed:
                kept[name.replace("-stop", "-trail")] = level  #: raised to the trail
            keep(root / book.STOPS, [book.LEVELS, *kept.items()])
            moved[symbol] = level
    if settings is not None:
        _risks(root, kept, held)  #: after the fill's own stop is rested: R is its first stop's
    if settings is not None and bars:
        if refused is None:
            raise ValueError("restop.move: settings given, so a list to tell each refusal in")
        _profits(root, broker, held, named, bars, settings, refused, day)
    return moved
