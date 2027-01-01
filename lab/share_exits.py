"""A single share's buy on a price reached and its stop, filled inside the day from one bar."""

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk.store import Bar
from desk.trade_manager import Plan, sales, sized
from desk.trade_manager import sold_at as sold_at
from lab import history_bars, universe
from lab.share_triggers import breakouts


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


def _breakout_days(bars: Sequence[Bar], look_back: int) -> set[int]:
    """The session indexes share_triggers names as breakouts, asked once over the run's bars; a
    look-back under one session raises ValueError there."""
    return set(breakouts([float(b.high) for b in bars], [float(b.close) for b in bars], look_back))


def _buy(
    bars: Sequence[Bar], i: int, days: set[int], widest: Decimal
) -> tuple[Decimal, Decimal, Decimal | None] | None:
    """The next session's buy of a breakout close on bars[i]: (bought, stop, same-day sell)."""
    if i not in days:
        return None
    day = bars[i]
    bought, same_day = entry_day(bars[i + 1], day.high, day.low, widest)
    return None if bought is None else (bought, day.low, same_day)


def trades(bars: Sequence[Bar], look_back: int, widest: Decimal) -> list[Trade]:
    """Each close over the highest high of the look_back sessions before it buys the next session
    at that day's high, its stop that day's low (skipped when wider than widest); sold by the stop
    from the session of the buy; a breakout while held is ignored; one still held is open."""
    made: list[Trade] = []
    days = _breakout_days(bars, look_back)
    i = look_back
    while i < len(bars) - 1:
        entry = _buy(bars, i, days, widest)
        if entry is None:
            i += 1
            continue
        bought, stop, same_day = entry
        sale = (i + 1, same_day) if same_day is not None else _sale(bars, i + 2, stop)
        if sale is None:
            made.append(Trade(bars[i + 1].day, bought, stop, None, None))
            break
        made.append(Trade(bars[i + 1].day, bought, stop, bars[sale[0]].day, sale[1]))
        i = sale[0]
    return made


def managed(
    symbol: str, bars: Sequence[Bar], look_back: int, widest: Decimal, risk: Decimal, plan: Plan
) -> list[str]:
    """The same breakouts, each sized from the risk and sold by the plan, told a line a deal; a
    breakout while any share is held is ignored, a risk too small for one share is no trade."""
    told: list[str] = []
    days = _breakout_days(bars, look_back)
    i = look_back
    while i < len(bars) - 1:
        entry = _buy(bars, i, days, widest)
        shares = 0 if entry is None else sized(risk, entry[0], entry[1])
        if entry is None or not shares:
            i += 1
            continue
        bought, stop, _ = entry
        sold = sales(bars, i + 1, bought, stop, shares, plan)
        told.append(f"{symbol} bought {bars[i + 1].day} at {bought}, stop {stop}, {shares} shares")
        told += [
            f"{symbol} sold {bars[s.at].day} at {s.price}, {s.shares} shares ({s.why})"
            for s in sold
        ]
        held = shares - sum(s.shares for s in sold)
        if held:
            told.append(f"{symbol} still held, {held} shares")
        made = sum((s.price - bought) * s.shares for s in sold)
        told.append(f"{symbol} made {made} pounds before costs")
        if held:
            break
        i = sold[-1].at
    return told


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
    """Print each trade of SYMBOL LOOK_BACK WIDEST from its sealed daily bars, and with RISK PART
    FIRST DAYS [GAIN] each trade sized and sold by that plan (GAIN written 1R,2R names multiples of
    the first risk); 1 if it cannot be told."""
    symbol, look_back, widest, *words = argv
    held = next((line for line in universe.UNIVERSE if line.symbol == symbol), None)
    try:
        bars = (door or _door())(symbol)
        if words:
            risk, part, first, days, gain = words if len(words) == 5 else [*words, ""]
            named = gain.split(",") if "R" in gain else []
            if not all(word.endswith("R") and word[:-1].isdecimal() for word in named):
                raise ValueError(f"{gain} is not a list of whole multiples of the risk, as 1R,2R")
            risks = tuple(int(word[:-1]) for word in named)
            rise = Decimal(gain) if gain and not named else None
            plan = Plan(Decimal(part), int(first), int(days), rise, risks)
            if held is not None and held.currency != "GBP":
                sys.stdout.write(f"{symbol} is priced in {held.currency}: read pounds as that\n")
            for told in managed(symbol, bars, int(look_back), Decimal(widest), Decimal(risk), plan):
                sys.stdout.write(f"{told}\n")
        else:
            for t in trades(bars, int(look_back), Decimal(widest)):
                end = "still held (open)" if t.sold is None else f"sold {t.sold_on} at {t.sold}"
                sys.stdout.write(
                    f"{symbol} bought {t.bought_on} at {t.bought}, stop {t.stop}, {end}\n"
                )
    except ValueError as fault:
        sys.stdout.write(f"refused: {fault}\n")
        return 1
    sys.stdout.write("a share that still trades today, no answer\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
