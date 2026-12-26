"""A single share's buy on a price reached and its stop, filled inside the day from one bar."""

from decimal import Decimal

from desk.store import Bar


def sold_at(bar: Bar, stop: Decimal) -> Decimal | None:
    """The price a held share's stop sells at on this bar: its open when the day opens at or
    under the stop, the stop when the day only trades down to it, else None (still held)."""
    if bar.open <= stop:
        return bar.open
    if bar.low <= stop:
        return stop
    return None


def entry_day(
    bar: Bar, buy: Decimal, stop: Decimal, widest: Decimal
) -> tuple[Decimal | None, Decimal | None]:
    """The buy and same-day sell of a share bought when the price reaches buy: (None, None) when
    the stop sits further under buy than widest (a fraction) or the day never reaches buy; a day
    opening over buy is bought at its open; a bought day that also reaches the stop sells at
    the stop, the worse case of the two orders unknown inside a bar."""
    if buy - stop > buy * widest or bar.high < buy:
        return None, None
    if bar.open >= buy:
        return bar.open, sold_at(bar, stop)
    return buy, (stop if bar.low <= stop else None)
