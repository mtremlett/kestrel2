"""A line's half spread measured from its minute bid and ask quotes, at the open, the close and
over the day: the median and the worst tenth, as a per cent of the middle."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from math import ceil
from statistics import median

from desk import lines, venues
from desk.lines import Line
from desk.store import Refused

Quote = tuple[datetime, Decimal, Decimal]  #: a minute (UTC), its bid, its ask
Measure = tuple[Decimal, Decimal]  #: the median half spread and its worst tenth, per cent
EDGE = timedelta(minutes=30)  #: the first and the last half hour of continuous trading


def _percent(bid: Decimal, ask: Decimal) -> Decimal:
    """The half spread as a per cent of the middle."""
    return (ask - bid) / 2 / ((ask + bid) / 2) * 100


def _measure(values: list[Decimal], line: str, window: str) -> Measure:
    """The median and the nearest-rank ninetieth percentile of a window's half spreads."""
    if not values:
        raise ValueError(f"{line}: no quote in the {window}: its spread cannot be told")
    ranked = sorted(values)
    return median(ranked), ranked[ceil(len(ranked) * 9 / 10) - 1]


def measure(line: str, venue: str, quotes: Iterable[Quote]) -> dict[str, Measure]:
    """The line's half spread at "open", "close" and over the "day" of continuous trading;
    a crossed or non-positive quote is refused by line and minute, an empty window named."""
    windows: dict[str, list[Decimal]] = {"open": [], "close": [], "day": []}
    for minute, bid, ask in quotes:
        if minute.tzinfo is None:
            raise ValueError(f"{line}: quote at {minute} has no time zone")
        if bid <= 0 or ask < bid:
            raise ValueError(
                f"{line}: quote at {minute:%Y-%m-%d %H:%M} is crossed or unpriced: "
                f"bid {bid} ask {ask}"
            )
        session = venues.hours(venue, minute.date())
        if not session.open <= minute < session.close:
            continue
        value = _percent(bid, ask)
        windows["day"].append(value)
        if minute < session.open + EDGE:
            windows["open"].append(value)
        if minute >= session.close - EDGE:
            windows["close"].append(value)
    return {name: _measure(values, line, name) for name, values in windows.items()}


JUDGED_FUNDS = ("VUAG", "CSP1", "EQQQ", "SGLN", "IBTM")  #: the London funds the ladder judges
#: the American funds the ladder judges on (RB-1158)
BOARD_FUNDS = ("VTI", "EFA", "EEM", "EWU", "TLT", "IEF", "GLD", "DBC", "IYR", "SHY")
WEEKS = 13
Asked = tuple[Line, date]
Ask = Callable[[Sequence[Asked]], Mapping[Asked, "tuple[Quote, ...] | Refused"]]


def _fund_row(venue: str, symbol: str, got: Mapping[date, tuple[Quote, ...] | Refused]) -> str:
    """One fund's line: weeks read, the three windows pooled, each week not read with its reason."""
    kept: list[Quote] = []
    lacking: list[str] = []
    for day in sorted(got):
        quotes = got[day]
        try:
            if isinstance(quotes, Refused):
                raise ValueError(quotes.reason)
            measure(symbol, venue, quotes)
        except ValueError as fault:
            lacking.append(f"{day} {fault}")
            continue
        kept.extend(quotes)
    head = f"{symbol} {WEEKS - len(lacking)} of {WEEKS} weeks"
    told = "; ".join(lacking)
    if not kept:
        return f"{head} not measured; not read: {told}"
    said = measure(symbol, venue, kept)
    cells = " ".join(f"{name} {said[name][0]:.4f} {said[name][1]:.4f}" for name in said)
    return f"{head} {cells}" + (f"; not read: {told}" if lacking else "")


def _table(venue: str, funds: Sequence[str], day: date, ask: Ask) -> str:
    """The venue's funds' half spreads over the thirteen weeks up to the day, a line a fund."""
    days = [day - timedelta(weeks=n) for n in range(WEEKS)]
    held = {symbol: lines.held(venue, symbol) for symbol in funds}
    given = ask([(line, d) for line in held.values() for d in days])
    return "\n".join(
        _fund_row(venue, symbol, {d: given[(line, d)] for d in days})
        for symbol, line in held.items()
    )


def thirteen_weeks(day: date, ask: Ask) -> str:
    """The five London funds' table."""
    return _table("LSE", JUDGED_FUNDS, day, ask)


def board_weeks(day: date, ask: Ask) -> str:
    """The ten American funds' table, in New York's hours."""
    return _table("US", BOARD_FUNDS, day, ask)


if __name__ == "__main__":
    from desk import history

    tables = {(): thirteen_weeks, ("US",): board_weeks}  #: no word: London; US: New York
    if (words := tuple(sys.argv[1:])) not in tables:
        sys.exit(f"no word for London's funds, US for New York's, not: {' '.join(words)}")
    now = datetime.now(UTC)
    said = tables[words](now.date(), lambda wanted: history.quotes(wanted, now))
    sys.stdout.write(said + "\n")
