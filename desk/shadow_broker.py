"""shadow_broker - THE SHADOW DESK'S OWN PRETEND BROKER (RB-892): it fills at the latest price,
rests stops, and remembers every order, fill, stop and cost in one journal in the shadow's
folder, a line added for each thing done and never rewritten. It takes no door, port or account
and opens no connection."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from desk.broker import Fill, Report, across_sides
from desk.lines import LINES, Line
from desk.orders import Order, Sale, charges, is_zoo, leg_of

SHADOW_JOURNAL = "broker.jsonl"  #: the broker's whole memory, in the shadow's folder

Price = Callable[[str], Decimal | None]  #: a symbol's latest price, or nothing
Rate = Callable[[Line], Decimal | None]  #: pounds per unit of a line's currency


@dataclass
class _Memory:
    orders: dict[str, str | None] = field(default_factory=dict)  #: id: why not filled whole
    fills: list[Fill] = field(default_factory=list)
    costs: dict[str, Decimal] = field(default_factory=dict)  #: pounds, by execution id
    #: the desk's resting stops, then the zoo's: symbol: (the stop's id, shares, level)
    stops: tuple[dict[str, tuple[str, int, Decimal]], ...] = field(default_factory=lambda: ({}, {}))

    def held(self, symbol: str) -> int:
        return sum(f.quantity for f in self.fills if f.symbol == symbol)

    def side_held(self, symbol: str) -> tuple[int, int]:
        """The desk's shares of the line and the zoo's: a sale takes its own side's first."""
        held = [0, 0]
        for fill in (f for f in self.fills if f.symbol == symbol):
            side = int(is_zoo(fill.order_id))
            own = fill.quantity if fill.quantity > 0 else -min(held[side], -fill.quantity)
            held[side] += own
            held[1 - side] += fill.quantity - own
        return held[0], held[1]

    def answer(self, order_id: str) -> Report:
        mine = tuple(f for f in self.fills if f.order_id == order_id)
        return Report(order_id, mine, self.orders[order_id])


def _replayed(path: Path) -> _Memory:
    """The journal replayed a line at a time; a line torn by a dying desk is an error raised."""
    memory = _Memory()
    if not path.exists():
        return memory
    with path.open(encoding="utf-8") as journal:
        for text in journal:
            done = json.loads(text)
            if "order" in done:
                order_id, why = done["order"]
                memory.orders[order_id] = why
            if "fill" in done:
                kept = done["fill"]
                price, day = Decimal(kept["price"]), date.fromisoformat(kept["day"])
                memory.fills.append(Fill(**{**kept, "price": price, "day": day}))
                memory.costs[kept["execution_id"]] = Decimal(done["cost"])
            for side, symbol, stop in done.get("stops", ()):
                if stop is None:
                    del memory.stops[side][symbol]
                else:
                    memory.stops[side][symbol] = (stop[0], stop[1], Decimal(stop[2]))
    return memory


def _journal(path: Path, **done: object) -> None:
    """One thing done, on one line: an order with its fill, its cost and the stop it left."""
    with path.open("a", encoding="utf-8") as journal:
        journal.write(json.dumps(done, default=str) + "\n")


class Shadow:
    """A broker.Restopping over one folder. Nothing is left working: what an order does not
    fill at once is cancelled. Each call reads the journal, so a later process finds it all."""

    def __init__(
        self, folder: Path, price: Price, rate: Rate, clock: Callable[[], datetime]
    ) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self._path = folder / SHADOW_JOURNAL
        self._price, self._rate, self._clock = price, rate, clock

    def place(self, order: Order | Sale) -> Report:
        """Fill at the latest price or not at all; a buy rests one stop for the shares held."""
        memory = _replayed(self._path)
        symbol, sale = order.line.symbol, isinstance(order, Sale)
        price, fx = self._price(symbol), self._rate(order.line)
        shares = min(order.quantity, max(memory.held(symbol), 0)) if sale else order.quantity
        why = None
        if price is None or fx is None:
            shares, why = 0, f"no {'price' if price is None else 'rate'} for {symbol}"
        elif order.limit is not None and (price < order.limit if sale else price > order.limit):
            shares, why = 0, f"{symbol} at {price} does not reach the limit {order.limit}"
        elif shares < order.quantity:
            why = f"{shares} of {order.quantity} filled: no more is held"
        why = None if why is None else f"{order.order_id}: {why}"
        done: dict[str, object] = {"order": (order.order_id, why)}
        if shares and price is not None and fx is not None:
            signed = -shares if sale else shares
            done |= self._fill(memory, order.order_id, order.line, signed, price, fx)
            side, held = int(is_zoo(order.order_id)), memory.side_held(symbol)
            if isinstance(order, Order):
                rests = (f"{order.order_id}-stop", held[side], order.stop)
                done["stops"] = [(side, symbol, rests)]
            else:  #: no side's stop may guard more than that side still holds
                done["stops"] = [
                    (i, symbol, (stop[0], held[i], stop[2]) if held[i] else None)
                    for i, stops in enumerate(memory.stops)
                    if (stop := stops.get(symbol)) and stop[1] > held[i]
                ]
        _journal(self._path, **done)
        return _replayed(self._path).answer(order.order_id)

    def look(self) -> tuple[str, ...]:
        """Sell each stop whose line is at or under it, at that price. Gives the lines whose
        stops could not be tested, for want of a price or a rate: their stops still rest."""
        untested: set[str] = set()
        for side, stops in enumerate(_replayed(self._path).stops):
            for symbol, (stop_id, shares, level) in stops.items():
                line = next(line for line in LINES if line.symbol == symbol)
                price, fx = self._price(symbol), self._rate(line)
                if price is None or fx is None:
                    untested.add(symbol)
                elif price <= level:
                    memory = _replayed(self._path)  #: the next fill takes the next execution id
                    sold = self._fill(memory, stop_id, line, -shares, price, fx)
                    _journal(self._path, **sold, stops=[(side, symbol, None)])
        return tuple(sorted(untested))

    def _fill(
        self, memory: _Memory, order_id: str, line: Line, quantity: int, price: Decimal, fx: Decimal
    ) -> dict[str, object]:
        """The next fill and its cost, as the journal keeps them, added to memory's fills."""
        execution = f"S{len(memory.fills) + 1:05}"
        day = self._clock().date()
        fill = Fill(execution, order_id, line.symbol, quantity, price, day)
        memory.fills.append(fill)
        cost = charges(line, leg_of(order_id, quantity), abs(quantity), price, fx).total
        return {"fill": asdict(fill), "cost": cost}

    def report(self, order_id: str) -> Report | None:
        """What was done with an order id, or None if it never came."""
        memory = _replayed(self._path)
        return memory.answer(order_id) if order_id in memory.orders else None

    def fills(self) -> tuple[Fill, ...]:
        """Every fill, in the order made."""
        return tuple(_replayed(self._path).fills)

    def costs(self) -> dict[str, Decimal]:
        """Each fill's cost in pounds, by its execution id; its price does not hold it."""
        return _replayed(self._path).costs

    def holdings(self) -> tuple[tuple[str, int], ...]:
        """Each line held and its shares."""
        memory = _replayed(self._path)
        symbols = sorted({f.symbol for f in memory.fills})
        return tuple((symbol, memory.held(symbol)) for symbol in symbols if memory.held(symbol))

    def sides(self) -> tuple[tuple[tuple[str, int], ...], ...]:
        """The resting stops' shares, the desk's and then the zoo's."""
        return tuple(
            tuple((symbol, shares) for symbol, (_, shares, _) in sorted(side.items()))
            for side in _replayed(self._path).stops
        )

    def stops(self) -> tuple[tuple[str, int], ...]:
        """Each line's resting stops summed to one entry."""
        return across_sides(self.sides())

    def cancel(self) -> tuple[str, ...]:
        """Nothing is ever left working, so there is nothing to cancel; the stops stay."""
        return ()

    def restop(self, symbol: str, level: Decimal, zoo: bool = False) -> None:
        """Move one side's resting stop to level; the next look tests it."""
        stops = _replayed(self._path).stops[zoo]
        if symbol not in stops:
            raise ValueError(f"{symbol}: no stop rests to be moved")
        stop_id, shares, _ = stops[symbol]
        _journal(self._path, stops=[(int(zoo), symbol, (stop_id, shares, level))])

    def cancel_stop(self, symbol: str, zoo: bool = False) -> None:
        """Take one side's resting stop off the line."""
        if symbol not in _replayed(self._path).stops[zoo]:
            raise ValueError(f"{symbol}: no stop rests to be cancelled")
        _journal(self._path, stops=[(int(zoo), symbol, None)])
