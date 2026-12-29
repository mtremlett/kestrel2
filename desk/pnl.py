"""pnl - THE HOURLY PROFIT AND LOSS, in a few lines for his phone. One pure function: the
book and the bars in, words out. The day's profit is what the desk gained since the last
close, after every cost (the one cost model, desk/orders.py): what it held then moved from
that close to the newest bar, and each of today's fills from its price to that bar. Pounds
at the day's rate, exact, rounded once to the penny where it is told (B4). Beside it, what
the capital would have gained simply holding the market (the yardstick), and each holding's
move. A line with no bar yet today is told so, never as calm."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from pathlib import Path

from desk import bars, book, halt, order_times, venues
from desk.broker import Fill
from desk.day_parts import records
from desk.lines import YARDSTICK, Line
from desk.orders import charges, leg_of, pennies
from desk.spans import Five, Timed
from desk.store import Bar

BAR = timedelta(minutes=5)
#: each span of bars by its width in minutes: his name for it and the store's
BAR_WIDTHS = {1: ("1m", "1m"), 5: ("5m", bars.FIVE), 60: ("1h", "1h")}


class Mood(Enum):
    """The desk's state, as the message tells it."""

    TRADING = "✅ trading"
    HALTED = "⏸️ halted"
    KILLED = "🛑 killed"


GATEWAY_DOWN_LINE = "🔌 NOT trading: the paper Gateway is down since {:%H:%M} UK"


def down(now: datetime, since: datetime) -> str:
    """The message while the paper Gateway is down: the state first, no profit told as calm."""
    return (
        f"📊 Desk {venues.uk_time(now):%H:%M} UK\n{GATEWAY_DOWN_LINE.format(venues.uk_time(since))}"
    )


def _sign(amount: Decimal) -> str:
    return "+" if amount > 0 else "-" if amount < 0 else ""


def icon(amount: Decimal | None) -> str:
    """One icon for a gain, a loss, or nothing."""
    return "⚪" if not amount else "🟢" if amount > 0 else "🔴"


def _move(close: Decimal, now: Decimal | None) -> Decimal | None:
    """A price's move since the close, exact, as a fraction; None with no bar today."""
    return None if now is None else now / close - 1


def _percent(move: Decimal | None, base: str, shut: bool = False) -> str:
    if move is None:
        return "shut today" if shut else "no bar yet"
    percent = pennies(move * 100)
    return f"{_sign(percent)}{abs(percent)}% {base}"


def _pounds(amount: Decimal) -> str:
    return f"{_sign(amount)}£{abs(amount):,.2f}"


def _base(
    symbol: str, close: Decimal, before: Mapping[str, int], fills: Sequence[Fill], since: str
) -> tuple[Decimal, str]:
    """The price a line's move is measured from, and the name of that base: the close (since),
    or, for a line not held at the close and bought today, its average buy price."""
    buys = [fill for fill in fills if fill.symbol == symbol and fill.quantity > 0]
    if before.get(symbol, 0) or not buys:
        return close, since
    bought = sum(fill.quantity for fill in buys)
    return sum((fill.quantity * fill.price for fill in buys), Decimal(0)) / bought, "since bought"


def _gain(
    lines: Sequence[Line],
    before: Mapping[str, int],
    fills: Sequence[Fill],
    closes: Mapping[str, Decimal],
    last: Mapping[str, Decimal],
    rates: Mapping[str, Decimal],
) -> tuple[dict[str, int], Decimal]:
    """What is held now, and the day's gain in pounds, exact, after the costs of today's fills."""
    known = {line.symbol: line for line in lines}
    fx = {s: Decimal(1) if known[s].currency == "GBP" else rates[known[s].currency] for s in closes}
    price = {symbol: last.get(symbol, close) for symbol, close in closes.items()}
    held, gain = dict(before), Decimal(0)
    for symbol, shares in before.items():
        gain += shares * (price[symbol] - closes[symbol]) * fx[symbol]
    for fill in fills:
        symbol, leg = fill.symbol, leg_of(fill.order_id, fill.quantity)
        cost = charges(known[symbol], leg, abs(fill.quantity), fill.price, fx[symbol]).total
        gain += fill.quantity * (price[symbol] - fill.price) * fx[symbol] - cost
        held[symbol] = held.get(symbol, 0) + fill.quantity
    return held, gain


def _shut(lines: Sequence[Line], today: date) -> set[str]:
    """The symbols whose market has no session today."""
    return {x.symbol for x in lines if venues.sessions(x.venue, today, today) != (today,)}


def _notice(
    held: Mapping[str, int], moves: Mapping[str, Decimal | None], since: str, shut: set[str]
) -> list[str]:
    """One line naming each held line (and the market) with no fresh price, or none; a line
    whose market has no session today is shut, not unpriced."""
    unpriced = [
        s for s, shares in sorted(held.items()) if shares and moves.get(s) is None and s not in shut
    ]
    if moves[YARDSTICK.symbol] is None and YARDSTICK.symbol not in shut:
        unpriced.append("the market")
    if not unpriced:
        return []
    who = ", ".join(unpriced)
    return [f"⚠️ No fresh price for {who}: the day's figure holds them at the {since[6:]}"]


def late_spans(now: datetime, newest: Mapping[int, datetime | None], shut: bool) -> list[str]:
    """A line for each span (by its width in minutes) whose newest bar today is missing, or closed
    over two of its widths ago; none while the market is shut."""
    said = []
    for width, at in {} if shut else newest.items():
        if at is None:
            said.append(f"⚠️ {BAR_WIDTHS[width][0]} bars missing: none today")
        elif now - (at + timedelta(minutes=width)) > timedelta(minutes=2 * width):
            age = (now - at) // timedelta(minutes=1)
            said.append(f"⚠️ {BAR_WIDTHS[width][0]} bars late: the newest is {age} min old")
    return said


def _newest(hot: Path, line: Line, span: str, now: datetime) -> datetime | None:
    """The start of a line's newest bar of a span today in the fast store; none if it has none."""
    try:
        since = datetime.combine(now.date(), time(), UTC)
        held: Sequence[Five | Timed] = (
            bars.five(hot, line, since, now)
            if span == bars.FIVE
            else bars.timed(hot, line, span, since, now)
        )
    except (FileNotFoundError, LookupError):  #: never held: the span is told missing
        return None
    return held[-1].start if held else None


def spans_told(hot: Path, lines: Sequence[Line], now: datetime) -> str:
    """The late or missing spans across the lines whose market is open, each on its own line. A
    span is not asked about until its market has been open for two of its widths."""
    open_now = [(line, hours) for line in lines if (hours := venues.open_at(line.venue, now))]
    since = min((hours.open for _, hours in open_now), default=now)
    newest = {
        width: max(filter(None, (_newest(hot, x, span, now) for x, _ in open_now)), default=None)
        for width, (_, span) in BAR_WIDTHS.items()
        if now - since >= timedelta(minutes=2 * width)
    }
    return "".join(f"\n{said}" for said in late_spans(now, newest, shut=not open_now))


def report(
    now: datetime,
    closed: date,
    lines: Sequence[Line],
    before: Mapping[str, int],
    fills: Sequence[Fill],
    closes: Mapping[str, Decimal],
    last: Mapping[str, Decimal],
    rates: Mapping[str, Decimal],
    capital: Decimal,
    mood: Mood,
    own: Decimal | None = None,
    held: Mapping[str, int] | None = None,
    base: date | None = None,
) -> str:
    """The message: what was held at the last close (before), today's fills, each line's last
    close and newest bar price (last, absent when it has none today), the day's pounds per
    unit of currency, the capital, and the desk's state. Every figure names its base: the day
    and a line held at the close are since that close (closed); a line bought today is since
    its average buy price, told "since bought". The day's own figure (own) is kept
    from the close of the record's day (base); held, the ledger's positions now,
    is the rows (never before plus fills)."""
    held_now, gain = _gain(lines, before, fills, closes, last, rates)
    held = held_now if held is None else held
    day = pennies(gain if own is None else own)
    since = f"since {closed:%a} close"
    shut, moves, names = _shut(lines, now.date()), {}, {}
    for symbol, close in closes.items():
        start, names[symbol] = _base(symbol, close, before, fills, since)
        moves[symbol] = _move(start, last.get(symbol))
    rows = [
        f"{icon(moves[symbol])} {symbol} {shares} sh "
        + _percent(moves[symbol], names[symbol], symbol in shut)
        for symbol, shares in sorted(held.items())
        if shares
    ]
    move = moves[YARDSTICK.symbol]
    pounds = f"{_pounds(pennies(capital * move))} (" if move else ""
    worth = f"{pounds}{_percent(move, since, YARDSTICK.symbol in shut)}{')' if move else ''}"
    return "\n".join(
        [
            f"📊 Desk {venues.uk_time(now):%H:%M} UK",
            f"{icon(day)} Day {_pounds(day)} since {base or closed:%a} close, after costs",
            *_notice(held, moves, since, shut),
            *rows,
            f"{icon(move)} Holding the market: {worth}",
            mood.value,
        ]
    )


def told(
    root: Path,
    hot: Path,
    daily: Mapping[Line, Sequence[Bar]],
    rates: Mapping[str, Decimal],
    capital: Decimal,
    now: datetime,
) -> str:
    """The message for a moment in UTC, from the ledger at root, the fast store of
    five-minute bars at hot and each line's daily bars (a line with none before today is not
    asked about unless held). A bar is read once it has ended."""
    today, mood = now.date(), Mood.TRADING
    before = book.positions(root, today - timedelta(days=1))
    fills = [fill for fill in book.fills(root) if fill.day == today]
    needed = {*before, *(fill.symbol for fill in fills), YARDSTICK.symbol}
    closes, last = {}, {}
    closed = max(bar.day for history in daily.values() for bar in history if bar.day < today)
    for line, history in daily.items():
        if line.symbol not in needed:
            continue
        closes[line.symbol] = [bar for bar in history if bar.day < today][-1].close
        try:
            ended = bars.five(hot, line, datetime.combine(today, time(), UTC), now)
        except LookupError:  #: the store never held a bar of the line: it has none today
            continue
        if news := [bar for bar in ended if bar.start + BAR <= now]:
            last[line.symbol] = news[-1].close
    if halt.in_force(root):
        mood = Mood.HALTED
    if book.killed(root):
        mood = Mood.KILLED
    held = book.positions(root)
    if missing := sorted(
        s for s in {*before, *held, *(f.symbol for f in fills)} if s not in closes
    ):
        return _unpriced(now, closed, held, closes, last, missing, mood) + _wordless(root, now)
    own, base = _records_basis(root, daily, closes, last, rates, today)
    said = report(
        now, closed, list(daily), before, fills, closes, last, rates, capital, mood, own, held, base
    )
    return said + _wordless(root, now)


def _unpriced(
    now: datetime,
    closed: date,
    held: Mapping[str, int],
    closes: Mapping[str, Decimal],
    last: Mapping[str, Decimal],
    missing: Sequence[str],
    mood: Mood,
) -> str:
    """The message when a line's market gave no daily prices: each such line named with its
    shares and no price, the day's profit not known (no pounds), the rest told as usual."""
    since = f"since {closed:%a} close"
    rows = [
        f"⚪ {symbol} {shares} sh no price"
        if symbol in missing
        else f"{icon(move := _move(closes[symbol], last.get(symbol)))} {symbol} {shares} sh "
        + _percent(move, since)
        for symbol, shares in sorted(held.items())
        if shares
    ]
    if YARDSTICK.symbol in closes:
        market = _percent(_move(closes[YARDSTICK.symbol], last.get(YARDSTICK.symbol)), since)
    else:
        market = "no price"
    return "\n".join(
        [
            f"📊 Desk {venues.uk_time(now):%H:%M} UK",
            f"⚪ Day not known: no price for {', '.join(missing)}",
            *rows,
            f"⚪ Holding the market: {market}",
            mood.value,
        ]
    )


def _wordless(root: Path, now: datetime) -> str:
    """A line naming each of the desk's orders sent since midnight UK that ended unfilled with
    none of the broker's words kept (order_times.wordless), or nothing when there is none."""
    uk = venues.uk_time(now)
    midnight = datetime.combine(uk.date(), time(), uk.tzinfo)
    if not (root / order_times.TIMES).exists() or not (
        unsaid := order_times.wordless(root, midnight)
    ):
        return ""
    return "\n🚨 Desk: unfilled, no word of the broker kept: " + ", ".join(unsaid)


def _records_basis(
    root: Path,
    daily: Mapping[Line, Sequence[Bar]],
    closes: Mapping[str, Decimal],
    last: Mapping[str, Decimal],
    rates: Mapping[str, Decimal],
    today: date,
) -> tuple[Decimal, date]:
    """The day's gain and its record's day: the gain as the day's record (desk.day.publish) takes
    it, at the newest bars: what is held now, less what the last record that carried a profit kept
    it worth, with the money moved by every fill that record has not counted (book.dealt), after
    their costs."""
    kept = [r for r in records(root) if r.profit is not None]
    since, opened, counted = (
        (kept[-1].day, kept[-1].worth, kept[-1].counted)
        if kept
        else (today - timedelta(days=1), Decimal(0), 0)
    )
    cash, costs = book.dealt(root, daily, today, since, counted)
    money = {line.symbol: line.currency for line in daily}
    worth = sum(
        (
            shares
            * last.get(symbol, closes[symbol])
            * (Decimal(1) if money[symbol] == "GBP" else rates[money[symbol]])
            for symbol, shares in book.positions(root).items()
        ),
        Decimal(0),
    )
    return worth - opened + cash - costs.total, since
