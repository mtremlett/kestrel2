"""book_parts2 - THE LEDGER FILE: the fills the desk has recorded, read and added to under the
broker's ids, the found ones apart, and the stop levels it rested. desk.book builds on it and gives
these to its callers under the same names."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping
from datetime import date
from decimal import Decimal
from operator import attrgetter
from pathlib import Path

from desk.book_parts import Rows, add, keep, pounds_per, read_once
from desk.broker import Fill
from desk.handpark import is_foreign
from desk.lines import TRADED, Line
from desk.orders import BALANCED_WORD, Order, Sale, cost, pennies
from desk.orders_size import FIVE_TIMES
from desk.risk import AtRisk, Unrated

LEDGER = "ledger.csv"
STOPS, LEVELS = "stops.csv", ("stop", "level")  #: each buy's stop level, kept as the buy goes
SIZE_FILE = "sizes.csv"  #: how each buy's size came to be, a row an order (keep_size)
SIZE_COLUMNS = ("order_id", "shares", "price", "rate", "stop", "cost", "at_risk", "counted")
COLUMNS = ("execution_id", "order_id", "symbol", "quantity", "price", "day")


def levels(root: Path) -> dict[str, Decimal]:
    """THE STOPS THE DESK RESTED, by buy ("<buy>-stop"): a history, not a register of live ones."""
    if not (path := root / STOPS).exists():
        return {}
    with path.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    if rows[:1] != [list(LEVELS)]:
        raise ValueError(f"{path}: not the desk's stop levels")
    return {name: Decimal(level) for name, level in rows[1:]}


def fills(root: Path) -> tuple[Fill, ...]:
    """Every fill the desk has recorded, in the order it learned of them; found ones are apart."""
    path = root / LEDGER
    return read_once(path, _APART)[0] if path.exists() else ()


def found(root: Path) -> tuple[Fill, ...]:
    """THE FILLS FOUND, not traded: on the account under an order id that is not the desk's own."""
    path = root / LEDGER
    return read_once(path, _APART)[1] if path.exists() else ()


#: the ledger read: the desk's fills, the found, and every row by its fill (_revision), as kept
Apart = tuple[tuple[Fill, ...], tuple[Fill, ...], dict[str, Fill]]


def _told_apart(kept: Apart, rows: list[list[str]]) -> Apart:
    """The ledger's rows told apart once for every ask (read_once): the desk's, and the found;
    a fill added (book_parts.add) is told apart alone, as the ledger keeps one row an execution."""
    new = _fills(rows)
    apart = {fill.execution_id for fill in new if is_foreign(fill.order_id)}
    ours = tuple(f for f in new if f.execution_id not in apart)
    named = {**kept[2], **{_revision(f.execution_id)[0]: f for f in new}}
    return (*kept[0], *ours), (*kept[1], *(f for f in new if is_foreign(f.order_id))), named


def _ledger(root: Path) -> dict[str, Fill]:
    """The ledger by fill (_revision), each at the version kept; read again only once it changed."""
    path = root / LEDGER
    return read_once(path, _APART)[2] if path.exists() else {}


def _body(rows: list[list[str]]) -> list[list[str]]:
    if rows[:1] != [list(COLUMNS)]:
        raise ValueError("not the desk's ledger")
    return rows[1:]


def _fills(rows: list[list[str]]) -> tuple[Fill, ...]:
    """The ledger's rows, every row a fill."""
    return tuple(
        Fill(e, o, y, int(q), Decimal(p), date.fromisoformat(d)) for e, o, y, q, p, d in rows
    )


_APART = Rows(lambda rows: _told_apart(((), (), {}), _body(rows)), _told_apart)


def _revision(execution_id: str) -> tuple[str, int]:
    """An execution id as its fill and version: a correction changes the last part (.01 to .02)."""
    fill, _, last = execution_id.rpartition(".")
    return (fill, int(last)) if last.isdecimal() and fill else (execution_id, 0)


def _record(root: Path, new: Iterable[Fill]) -> None:
    """Add the fills not in the ledger; a corrected fill replaces its earlier version. Fills of
    their own only are added at its end (book_parts.add), so the ledger read is grown by them."""
    kept = _ledger(root)
    held = {fill.execution_id for fill in kept.values()}
    fresh = [fill for fill in new if fill.execution_id not in held]
    named = [_revision(fill.execution_id)[0] for fill in fresh]
    if not fresh:
        return
    alone = len(set(named)) == len(named) and not kept.keys() & set(named)
    if alone and add(root / LEDGER, COLUMNS, map(_row, fresh)):
        return
    latest = dict(kept)
    for fill in fresh:
        name = _revision(fill.execution_id)[0]
        latest[name] = max(latest.get(name, fill), fill, key=lambda f: _revision(f.execution_id)[1])
    if tuple(latest.values()) != tuple(kept.values()):
        keep(root / LEDGER, [COLUMNS, *map(_row, latest.values())])


def swap(root: Path, out: Collection[str], new: Iterable[Fill]) -> None:
    """The fills of the ids out (stand-ins, whose real fills are now told) replaced by new, in one
    write: a reader never sees the shares gone, nor counted twice."""
    real = {f.execution_id: f for f in new}
    kept = [f for f in _ledger(root).values() if f.execution_id not in {*out, *real}]
    keep(root / LEDGER, [COLUMNS, *map(_row, (*kept, *real.values()))])


_row = attrgetter(*COLUMNS)  #: a fill as the ledger keeps it: its fields, never deep-copied


def adopt(root: Path, line: Line, shares: int, price: Decimal, on: date) -> None:
    """Write a stranger's shares into the ledger as bought on the day at price (the line's last
    close, the broker having given none) under an order of the stranger's own, so the book is
    the broker's and a sale of them can be sent."""
    order_id = f"{on:%Y%m%d}-stranger-{line.symbol}"
    _record(root, [Fill(f"stranger-{on}-{line.symbol}", order_id, line.symbol, shares, price, on)])


def keep_size(root: Path, order: Order) -> None:
    """HOW A BUY'S SIZE CAME TO BE (SIZ-01): shares, price, rate, stop, cost, pounds at risk and
    the dearer of price and live they were counted at (an older row kept as written). One an id."""
    path, rows = root / SIZE_FILE, _sizes(root)
    at_stop = order.quantity * (order.price - order.stop) * order.fx
    figures = (order.quantity, order.price, order.fx, order.stop)
    money = (pennies(cost(order)), pennies(at_stop))
    counted = max(order.price, order.market or order.price)
    rows[order.order_id] = [str(v) for v in (order.order_id, *figures, *money, counted)]
    keep(path, [SIZE_COLUMNS, *rows.values()])


def counted(root: Path) -> dict[str, Decimal]:
    """The price each kept buy's shares were counted at, by order id; a row kept before its
    `counted` column, or none, gives no price: that buy's size is not known, never guessed."""
    whole = len(SIZE_COLUMNS)
    return {k: Decimal(r[whole - 1]) for k, r in _sizes(root).items() if len(r) == whole}


def _sizes(root: Path) -> dict[str, list[str]]:
    """The size rows kept, by order id, as written (an older row lacks `counted`)."""
    path = root / SIZE_FILE
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as kept:
        return {r[0]: r for r in list(csv.reader(kept))[1:]}


def rest(root: Path, order: Order) -> None:
    """A buy's stop level and the rate it was sized at ("<buy>-fx"), kept once as it goes: the
    broker may lose the stop, and the rate prices the line's open risk (at_risk). A five-times
    buy's leverage is kept too ("<buy>-five"): the broker's word of one working names no line."""
    name, kept = f"{order.order_id}-stop", levels(root)
    if name not in kept:
        fx = (f"{order.order_id}-fx", order.fx)
        rows = [*kept.items(), (name, order.stop), fx]
        if order.line.leverage >= FIVE_TIMES:
            rows.append((f"{order.order_id}-five", Decimal(order.line.leverage)))
        keep(root / STOPS, [LEVELS, *rows])


def at_risk(
    root: Path, held: Mapping[str, int], order: Order | Sale, kind: Callable[[str], str]
) -> AtRisk | None:
    """THE POUNDS AT RISK OF EACH LINE THE DESK HOLDS, for a buy's open-risk cap (orders.gate,
    O236 (d)): held is the desk's shares (book.side), each line's at risk the sum over its buys
    (_over_buys), and never under all its shares x (the price of the desk's newest buy of it - the
    stop kept for that buy; none kept, nothing under it), in pounds (_fx).
    None for a sale, which adds none, for the zoo's and the incubation's
    buys: each side its own room (his 22 Nov ruling), the cap is the desk's own book's; and for
    the holding's own buys (full_pounds), which the cap never sizes or refuses (his 29 Dec). A
    line whose newest buy is the holding's is left out: its shares are no other buy's risk."""
    if isinstance(order, Sale) or kind(order.order_id) != "desk" or order.full_pounds is not None:
        return None
    kept, rate = levels(root), pounds_per(root)
    ours = [f for f in fills(root) if kind(f.order_id) == "desk"]
    buys, unsold = {f.symbol: f for f in ours if f.quantity > 0}, _since_flat(ours)
    money = {line.symbol: line.currency for line in (*TRADED, order.line)}
    risk = dict[str, Decimal | Unrated]()
    for symbol, shares in held.items():
        buy = buys.get(symbol)
        if buy is not None and buy.order_id.split("-")[1:2] == [BALANCED_WORD]:
            continue
        currency = money.get(symbol, UNLISTED)
        fx = _fx(buy, currency, kept, rate)
        if buy is None or isinstance(fx, Unrated):
            risk[symbol] = fx if isinstance(fx, Unrated) else Unrated(UNLISTED)
            continue
        stop = kept.get(f"{buy.order_id}-stop")
        newest = shares * (buy.price - (stop or Decimal(0))) * fx
        each = _over_buys(shares, unsold[symbol], stop, currency, kept, rate)
        risk[symbol] = each if isinstance(each, Unrated) else max(newest, each)
    return risk


UNLISTED = "a line the desk bought none of, or the master does not list"


def _since_flat(done: Iterable[Fill]) -> dict[str, list[Fill]]:
    """Each line's buys since it last held nothing: the shares of an earlier one are all sold."""
    held, bought = Counter[str](), defaultdict[str, list[Fill]](list)
    for fill in sorted(done, key=attrgetter("day")):
        held[fill.symbol] += fill.quantity
        if fill.quantity > 0:
            bought[fill.symbol].append(fill)
        if held[fill.symbol] <= 0:
            del held[fill.symbol]
            bought.pop(fill.symbol, None)
    return bought


def _over_buys(
    shares: int,
    bought: Iterable[Fill],
    stop: Decimal | None,
    currency: str,
    kept: Mapping[str, Decimal],
    rate: Callable[[str, date], Decimal],
) -> Decimal | Unrated:
    """The held shares' pounds at risk, each buy's from its own price, at its own rate, down to
    the line's one stop: it rests for every share at the newest buy's level, trailed or not (None:
    none is kept for that buy, and each counts to its own). Which shares were sold is not known:
    those with the most at risk are taken as held, and any no buy accounts for are counted as the
    most. Unrated if any buy's rate is not known."""
    each: list[tuple[Decimal, int]] = []
    for buy in bought:
        fx = _fx(buy, currency, kept, rate)
        if isinstance(fx, Unrated):
            return fx
        own = kept.get(f"{buy.order_id}-stop", Decimal(0))
        under = buy.price - (own if stop is None else stop)
        each.append((max(under, Decimal(0)) * fx, buy.quantity))
    each.sort(reverse=True)
    total, left = Decimal(0), shares
    for one, quantity in each:
        total += min(left, quantity) * one
        left -= min(left, quantity)
    return total + left * each[0][0] if each else total


def _fx(
    buy: Fill | None,
    currency: str,
    kept: Mapping[str, Decimal],
    rate: Callable[[str, date], Decimal],
) -> Decimal | Unrated:
    """Pounds per unit of a held line's currency: the rate its buy was sized at (rest); a pound's,
    one; else, a buy made before rates were kept, the rate kept for its day. Unrated if none is
    known (no buy, no listed currency, no rate kept), never guessed."""
    if buy is not None and f"{buy.order_id}-fx" in kept:
        return kept[f"{buy.order_id}-fx"]
    if currency == "GBP":
        return Decimal(1)
    try:
        return Unrated(currency) if buy is None else rate(currency, buy.day)
    except ValueError:  #: pounds_per's own word: no rate kept for that day
        return Unrated(currency)
