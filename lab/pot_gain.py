"""pot_gain - THE FROZEN LIST'S OWN GAIN over the sixty sessions (RB-1266): its own fills alone,
their worth at the last close less that at the close before the first, plus sales, less buys and
every cost, in pounds at each day's kept rate, as a percent of the capital."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, keeper, venues
from desk.broker import Fill
from desk.command import CAPITAL
from desk.lines import TRADED, Line
from desk.orders import charges, is_intraday, leg_of, strategy_of
from desk.orders_parts import QUOTED

SESSION_REACH = timedelta(14)  #: far enough back to hold a venue's last session


def _rate(rates: Mapping[tuple[date, str], Decimal], line: Line, on: date) -> Decimal:
    """Pounds per unit of the line's currency on a day, as kept; LookupError when it is not."""
    if line.currency == "GBP":
        return Decimal(1)
    if (kept := rates.get((on, line.currency))) is None:
        raise LookupError(f"no {line.currency} rate is kept on {on}, for {line.symbol}")
    return kept


def _cash(line: Line, fill: Fill, fx: Decimal) -> Decimal:
    """What a fill brought in pounds after every cost: below nothing for a buy."""
    quoted = is_intraday(fill.order_id) and line.symbol in QUOTED
    leg = leg_of(fill.order_id, fill.quantity)
    paid = charges(line, leg, abs(fill.quantity), fill.price, fx, quoted).total
    return -fill.quantity * fill.price * fx - paid


def percent(data: Path, books: Sequence[str], first: date, last: date) -> Decimal:
    """The gain of the fills whose order names one of `books`, from the close before `first` to
    that of `last`; a close or a rate wanted and not kept is a LookupError naming it."""
    root = data / "desk"
    rates = book.rates_kept(root)
    own = [f for f in book.fills(root) if f.day <= last and strategy_of(f.order_id) in books]
    lines = {line.symbol: line for line in TRADED}
    gain = Decimal(0)
    ends: list[tuple[Line, int, date]] = []  #: shares to be worth at a close, signed into the gain
    for symbol in sorted({f.symbol for f in own}):
        line, mine = lines[symbol], [f for f in own if f.symbol == symbol]
        dealt = (f for f in mine if f.day >= first)
        gain += sum((_cash(line, f, _rate(rates, line, f.day)) for f in dealt), Decimal(0))
        before = -sum(f.quantity for f in mine if f.day < first)
        after = sum(f.quantity for f in mine)
        for shares, by in ((before, first - timedelta(1)), (after, last)):
            if shares:
                ends.append((line, shares, venues.sessions(line.venue, by - SESSION_REACH, by)[-1]))
    if ends:
        wanted = tuple(dict.fromkeys(line for line, _, _ in ends))
        bars, _ = keeper.saved(data, last + timedelta(1), wanted)
        for line, shares, on in ends:
            close = next((bar.close for bar in bars[line] if bar.day == on), None)
            if close is None:
                raise LookupError(f"no close of {line.symbol} is kept for {on}")
            gain += shares * close * _rate(rates, line, on)
    return gain / CAPITAL * 100


def beside(
    data: Path, books: Sequence[str], first: date, last: date, ends: tuple[Decimal, Decimal]
) -> tuple[str, list[str]]:
    """The gain in words beside the range's two ends, and what it leaves the gate wanting."""
    try:
        gain = percent(data, books, first, last)
    except LookupError as unread:
        return "", [f"the list's own gain ({unread})"]
    outside = [] if ends[0] <= gain <= ends[1] else ["a gain inside the range"]
    return f", gain {gain:.4f}", outside
