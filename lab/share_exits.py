"""A single share's buy on a price reached and its stop, filled inside the day from one bar."""

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk.store import Bar
from lab import history_bars, universe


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


@dataclass(frozen=True)
class Trade:
    """One share's trade: bought the day after a breakout with its stop; sold is None while held."""

    bought_on: date
    bought: Decimal
    stop: Decimal
    sold_on: date | None
    sold: Decimal | None


def _sale(bars: Sequence[Bar], start: int, stop: Decimal) -> tuple[int, Decimal] | None:
    """The first session from start on whose bar sells the stop: (its index, price), or None."""
    for k in range(start, len(bars)):
        price = sold_at(bars[k], stop)
        if price is not None:
            return k, price
    return None


def trades(bars: Sequence[Bar], look_back: int, widest: Decimal) -> list[Trade]:
    """Each close over the highest high of the look_back sessions before it buys the next session
    at that day's high, its stop that day's low (skipped when wider than widest); sold by the stop
    from the session of the buy; a breakout while held is ignored; one still held is open."""
    made: list[Trade] = []
    i = look_back
    while i < len(bars) - 1:
        day = bars[i]
        if day.close <= max(b.high for b in bars[i - look_back : i]):
            i += 1
            continue
        bought, same_day = entry_day(bars[i + 1], day.high, day.low, widest)
        if bought is None:
            i += 1
            continue
        sale = (i + 1, same_day) if same_day is not None else _sale(bars, i + 2, day.low)
        if sale is None:
            made.append(Trade(bars[i + 1].day, bought, day.low, None, None))
            break
        made.append(Trade(bars[i + 1].day, bought, day.low, bars[sale[0]].day, sale[1]))
        i = sale[0]
    return made


def _door() -> Callable[[str], Sequence[Bar]]:
    """The sealed daily prices of a held line, by its symbol; a symbol not held is a ValueError."""
    read = history_bars.Daily(history_bars.database(Path(os.environ["KESTREL2_DATA"])), True)

    def door(symbol: str) -> Sequence[Bar]:
        for line in universe.UNIVERSE:
            if line.symbol == symbol:
                return read(line)
        raise ValueError(f"{symbol} is not held in the research list")

    return door


def main(argv: Sequence[str], door: Callable[[str], Sequence[Bar]] | None = None) -> int:
    """Print each trade of SYMBOL LOOK_BACK WIDEST from its sealed daily bars; 1 if not held."""
    symbol, look_back, widest = argv
    try:
        bars = (door or _door())(symbol)
    except ValueError as fault:
        sys.stdout.write(f"refused: {fault}\n")
        return 1
    for t in trades(bars, int(look_back), Decimal(widest)):
        end = "still held (open)" if t.sold is None else f"sold {t.sold_on} at {t.sold}"
        sys.stdout.write(f"{symbol} bought {t.bought_on} at {t.bought}, stop {t.stop}, {end}\n")
    sys.stdout.write("a share that still trades today, no answer\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
