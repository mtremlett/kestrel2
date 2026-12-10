"""orders_stop - THE ORDER'S STOP LEVELS: where the line's market has fallen 10%, the desk's one
ATR, the zoo rule's level 2 ATR under the price, and the stop a buy rests at. desk.orders gives
them to its callers."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Protocol

from desk.lines import Line
from desk.orders_parts2 import Refused
from desk.store import Bar

#: His ruling of 13 November 2026 (docs/DECISIONS.md): a stop where its market has fallen 10%.
STOP_FALL = Decimal("0.10")
ZOO_ATRS, ZOO_WINDOW = 2, 14  #: the zoo's stop: this many ATRs of this many bars under the price


def stop_under(line: Line, price: Decimal) -> Decimal:
    """THE STOP FOR A PRICE: where the line's market has fallen 10% from it. Sizing asks it at
    the signal close; the stop a fill is to rest at is asked at the fill's price, so a gap
    down puts it under the fill, never above it, and a gap up keeps it 10% under its own."""
    if STOP_FALL * line.leverage >= 1:
        raise ValueError(f"{line.symbol}: at {line.leverage} times, a 10% fall empties the line")
    return price * (1 - STOP_FALL * line.leverage)


class Ranged(Protocol):
    """A bar of any span (a daily Bar, a five-minute Candle): the range the ATR reads."""

    @property
    def high(self) -> Decimal:
        """The bar's high."""
        ...

    @property
    def low(self) -> Decimal:
        """The bar's low."""
        ...

    @property
    def close(self) -> Decimal:
        """The bar's close."""
        ...


def atr(line: Line, bars: Sequence[Ranged], window: int) -> Decimal:
    """THE DESK'S ONE ATR: the mean of the last `window` true ranges of a line's daily bars (each
    the high less the low, widened to the prior close on a gap). Every stop reads it; a line short
    of window + 1 bars is refused by name."""
    if len(bars) <= window:
        raise ValueError(f"{line.symbol}: {len(bars)} bars, an ATR({window}) needs {window + 1}")
    last = bars[-window - 1 :]
    ranges = (
        max(b.high, a.close) - min(b.low, a.close) for a, b in zip(last, last[1:], strict=False)
    )
    return sum(ranges, Decimal(0)) / window


def zoo_level(line: Line, price: Decimal, bars: Sequence[Ranged]) -> Decimal:
    """THE ZOO RULE'S STOP (money-zoo-stops, his 3 Dec): a rule declaring none rests 2 ATR(14) of
    its bars under the price, never under the 10% stop_under floor; a line short of 15 bars, or
    whose ATR puts the level at the price or above, keeps it. The zoo's path alone calls it."""
    floor = stop_under(line, price)
    if len(bars) <= ZOO_WINDOW:
        return floor
    level = price - ZOO_ATRS * atr(line, bars, ZOO_WINDOW)
    return level if floor < level < price else floor


def stop_of(
    line: Line,
    price: Decimal,
    market: Decimal | None,
    level: Decimal | None,
    name: str,
    bars: Sequence[Bar] | None,
) -> Decimal:
    """The stop a buy rests at: 2 ATR(14) of the line's own bars under the lower of the prices (the
    10% one where no bars are given), or a rule's level when that is tighter; a level not between
    0 and the price is refused, as is an ATR leaving the stop at or over the entry or under 0."""
    entry = min(price, market or price)
    if bars is not None and len(bars) <= ZOO_WINDOW:
        raise Refused(f"{name}: {len(bars)} bars, an ATR({ZOO_WINDOW}) needs {ZOO_WINDOW + 1}")
    stop = (
        stop_under(line, entry) if bars is None else entry - ZOO_ATRS * atr(line, bars, ZOO_WINDOW)
    )
    if not 0 < stop < entry:
        raise Refused(
            f"{name}: a stop of {stop} under {entry}: the ATR is nil or wider than the price"
        )
    if level is None:
        return stop
    if not 0 < level < price:
        raise ValueError(f"{name}: a stop level of {level} is not between 0 and the price {price}")
    return max(stop, level)
