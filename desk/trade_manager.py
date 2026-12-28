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
    of it) at whose reach the part is sold in place of at a close over the price paid. Or, in place
    of a gain, rising whole multiples of the first risk: a part each, due at a close, sold at the
    next open."""

    part: Decimal
    first: int
    days: int
    gain: Decimal | None = None
    risks: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if any(high <= low for low, high in zip((0, *self.risks), self.risks, strict=False)):
            raise ValueError(f"{self.risks} are not rising whole multiples over nought")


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


def multiples_due(
    close: Decimal, bought: Decimal, stop: Decimal, risks: tuple[int, ...]
) -> tuple[int, ...]:
    """The multiples of the first risk (bought less stop) this close is at or over bought by."""
    return tuple(k for k in risks if close >= bought + k * (bought - stop))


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


@dataclass
class _Holding:
    """What is still held of one buy: the sales made, the resting stop and what is waiting."""

    held: int
    level: Decimal
    left: tuple[int, ...]
    made: list[Sale]
    first_stop: Decimal
    due: int = 0
    parted: bool = False
    trailed_out: bool = False

    def part(self, at: int, price: Decimal, shares: int, bought: Decimal) -> None:
        """Sell one part (no more than is held); the rest's stop is then the price paid."""
        shares = min(shares, self.held)
        if shares:
            self.made.append(Sale(at, price, shares, "part"))
        self.level, self.held, self.parted = bought, self.held - shares, True

    def close(
        self, bars: Sequence[Bar], at: int, session: int, bought: Decimal, part: int, plan: Plan
    ) -> None:
        """Judge the close: the trail once a part is sold, then the part it sells or makes due."""
        bar, was_parted = bars[at], self.parted
        if was_parted:
            self.trailed_out = _under(bars, at, plan.days)
        if plan.risks:
            stop = self.first_stop
            now = () if session < plan.first else multiples_due(bar.close, bought, stop, self.left)
            self.due, self.left = len(now), self.left[len(now) :]
        elif not was_parted and (price := _part_price(bar, session, bought, plan)) is not None:
            self.part(at, price, part, bought)


def sales(
    bars: Sequence[Bar], entry: int, bought: Decimal, stop: Decimal, shares: int, plan: Plan
) -> list[Sale]:
    """Every sale of shares bought on bars[entry]; those not sold by the last bar are still held.
    A stop reached comes before that day's close; on the buy's day only its low can reach it."""
    now = _Holding(shares, stop, plan.risks, [], stop)
    part = int(shares * plan.part)
    for at in range(entry, len(bars)):
        bar = bars[at]
        if now.trailed_out:
            return [*now.made, Sale(at, bar.open, now.held, "average")]
        if now.due and bar.open > now.level:
            for _ in range(now.due):
                now.part(at, bar.open, part, bought)
        if not now.held:
            break
        price = (stop if bar.low <= stop else None) if at == entry else sold_at(bar, now.level)
        if price is not None:
            return [*now.made, Sale(at, price, now.held, "stop")]
        now.close(bars, at, at - entry + 1, bought, part, plan)
    return now.made
