"""A share's trade after the buy: sized from the risk, a part sold into strength, the stop then
moved to the price paid, the rest trailed under an average of closes. Pure: bars in, sales out."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from desk.store import Bar


@dataclass(frozen=True)
class Plan:
    """The caller's numbers: the part sold, the first session it may be sold in (the buy's day is
    session one), the days of the trailing average and, if named, the gain on the price paid (a part
    of it) at whose reach the part is sold in place of at a close over the price paid."""

    part: Decimal
    first: int
    days: int
    gain: Decimal | None = None


@dataclass(frozen=True)
class Sale:
    """One sale: the bar's index, its price, the whole shares and why."""

    at: int
    price: Decimal
    shares: int
    why: str


def sold_at(bar: Bar, stop: Decimal) -> Decimal | None:
    """The price a held share's stop sells at on this bar: its open when the day opens at or
    under the stop, the stop when the day only trades down to it, else None (still held)."""
    if bar.open <= stop:
        return bar.open
    if bar.low <= stop:
        return stop
    return None


def sized(risk: Decimal, bought: Decimal, stop: Decimal) -> int:
    """The whole shares whose fall from the price paid to the stop loses no more than risk."""
    return int(risk // (bought - stop)) if bought > stop else 0


def _under(bars: Sequence[Bar], at: int, days: int) -> bool:
    """Whether this close is under the average of the days closes ending with it."""
    if at + 1 < days:
        raise ValueError(f"the average needs {days} closes, {at + 1} are held to {bars[at].day}")
    return bars[at].close * days < sum(b.close for b in bars[at + 1 - days : at + 1])


def _part_price(bar: Bar, session: int, bought: Decimal, plan: Plan) -> Decimal | None:
    """The price the part sells at on this bar, or None while it still waits: the close over the
    price paid; with a gain named, the price with the gain on it (the open when over it) on a day
    after the buy's whose high reaches it."""
    if session < plan.first:
        return None
    if plan.gain is None:
        return bar.close if bar.close > bought else None
    target = bought * (1 + plan.gain)
    return max(bar.open, target) if session > 1 and bar.high >= target else None


def sales(
    bars: Sequence[Bar], entry: int, bought: Decimal, stop: Decimal, shares: int, plan: Plan
) -> list[Sale]:
    """Every sale of shares bought on bars[entry]; those not sold by the last bar are still held.
    A stop reached comes before that day's close; on the buy's day only its low can reach it."""
    made: list[Sale] = []
    level, held, parted, trailed_out = stop, shares, False, False
    for at in range(entry, len(bars)):
        bar = bars[at]
        if trailed_out:
            return [*made, Sale(at, bar.open, held, "average")]
        price = (stop if bar.low <= stop else None) if at == entry else sold_at(bar, level)
        if price is not None:
            return [*made, Sale(at, price, held, "stop")]
        if parted:
            trailed_out = _under(bars, at, plan.days)
        elif (price := _part_price(bar, at - entry + 1, bought, plan)) is not None:
            part = int(shares * plan.part)
            if part:
                made.append(Sale(at, price, part, "part"))
            level, held, parted = bought, held - part, True
            if not held:
                break
    return made
