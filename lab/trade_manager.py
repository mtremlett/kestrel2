"""A share's trade after the buy: sized from the risk, a part sold into strength, the stop then
moved to the price paid, the rest trailed under an average of closes. Pure: bars in, sales out."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from desk.store import Bar


@dataclass(frozen=True)
class Plan:
    """The caller's numbers: the part sold, the first session it may be sold in (the buy's day is
    session one) and the days of the trailing average."""

    part: Decimal
    first: int
    days: int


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


def _part(bar: Bar, session: int, bought: Decimal, shares: int, plan: Plan) -> int | None:
    """The shares the part sale takes at this close, or None while it still waits."""
    if session < plan.first or bar.close <= bought:
        return None
    return int(shares * plan.part)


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
        elif (part := _part(bar, at - entry + 1, bought, shares, plan)) is not None:
            if part:
                made.append(Sale(at, bar.close, part, "part"))
            level, held, parted = bought, held - part, True
            if not held:
                break
    return made
