"""day_money - WHAT THE BOOK IS WORTH, HOW HOT, AND HOW MUCH IT CONTROLS per underlying market,
each read from the saved bars and the ledger at a day's end."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, store_parts, venues
from desk.lines import YARDSTICK, Line
from desk.orders import pennies
from desk.risk import Unrated
from desk.store import Bar

NO_CLOSE_OWED = ": no close owed"  #: no comma: the record is a comma file; one home for the wording
NO_RATE_OWED = ": no rate in pounds owed"  #: its currency's rate missing for the day, one home


class CloseOwed(ValueError):
    """A held line's close is owed: a session of its venue since its newest bar, not suspended."""


def is_owed(mismatch: str) -> bool:
    """Whether a record's mismatch names a line owed its close or its rate (not a book that
    differs)."""
    return mismatch.endswith((NO_CLOSE_OWED, NO_RATE_OWED))


def worth(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    upto: date,
    only: book.Side | None = None,
    counted: int | None = None,
) -> tuple[Decimal, tuple[str, ...]]:
    """What the lines held at a day's end that have their close were worth, in pounds: each at
    its close then, at the rate kept for that very day. A held line owed its close is named
    (NO_CLOSE_OWED) and left out, never priced by an older bar: the day's profit is withheld, and
    the next record opens from the last that carried one. A held line with no rate kept for the
    day is named alike (NO_RATE_OWED), never priced at a guessed rate, and the day goes on (5 Dec,
    pattern 20). Of one side's lines alone if only names it, and of the fills a record counted."""
    lines, priced, refused = {line.symbol: line for line in archive}, [], []
    owner = book.owners(root, upto, counted)
    for s, shares in book.positions(root, upto, counted=counted).items():
        if only is not None and owner.get(s, book.Side.DESK) is not only:
            continue
        try:
            rate = book.rate(root, lines[s].currency, upto)
        except ValueError:  #: book.rate's own word: no rate kept for that day, carried or not
            refused.append(s + NO_RATE_OWED)
            continue
        try:
            priced.append(shares * close(archive, lines[s], upto) * rate)
        except CloseOwed:
            refused.append(s + NO_CLOSE_OWED)
    return sum(priced, Decimal(0)), tuple(refused)


def market(
    archive: Mapping[Line, Sequence[Bar]], capital: Decimal, since: date, day: date
) -> Decimal:
    """What the capital would have earned simply holding the yardstick from since to day."""
    return pennies(
        capital * (close(archive, YARDSTICK, day) / close(archive, YARDSTICK, since) - 1)
    )


def beside(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, capital: tuple[Decimal, Decimal]
) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    """WHAT A RECORD KEEPS BESIDE ITS PROFIT, each to the penny: the heat, the currency's gain
    (BIC-04) and the idle interest (BIC-03: capital and the yearly rate)."""
    split = fx_split(root, archive, day)
    earned = idle_interest(root, archive, day, *capital)
    fx = None if split is None else pennies(split[0] + split[2])
    return heat(root, archive, day), fx, None if earned is None else pennies(earned)


def heat(root: Path, archive: Mapping[Line, Sequence[Bar]], upto: date) -> Decimal | None:
    """The book's heat at a day's end, in pounds: each held line's shares times the larger of
    what falls from its newest buy's price to the stop kept for it, and the worst overnight
    gap down (a close to the next open) in its bars since that buy, at the day's rate. None
    if a held line's stop level or its rate for the day was never kept: the heat is not known."""
    kept, lines = book.levels(root), {line.symbol: line for line in archive}
    buys = {f.symbol: f for f in book.fills(root) if f.quantity > 0 and f.day <= upto}
    heat = Decimal(0)
    for symbol, shares in book.positions(root, upto).items():
        buy, line = buys[symbol], lines[symbol]
        if (stop := kept.get(f"{buy.order_id}-stop")) is None:
            return None
        saved = archive[line]
        bars = saved[
            store_parts.upto(saved, buy.day - timedelta(days=1)) : store_parts.upto(saved, upto)
        ]
        gaps = (before.close - after.open for before, after in zip(bars, bars[1:], strict=False))
        fall = max(buy.price - stop, *gaps, Decimal(0))
        try:
            heat += shares * fall * book.rate(root, line.currency, upto)
        except ValueError:  #: book.rate's own word: no rate kept for that day, so not known
            return None
    return pennies(heat)


def close(archive: Mapping[Line, Sequence[Bar]], line: Line, upto: date) -> Decimal:
    """The line's close at a day's end: its newest bar's by then. A session of its venue
    since that bar, the line not suspended, is a bar owed: an error, never an older price."""
    saved = archive.get(line, ())
    bars = saved[: store_parts.upto(saved, upto)]
    since = venues.sessions(line.venue, bars[-1].day, upto) if bars else (upto,)
    owed = [on for on in since if not bars or (on > bars[-1].day and on not in line.suspended)]
    if owed:
        raise CloseOwed(f"{upto}: no close of {line.symbol} for {owed}, so the day has no record")
    return bars[-1].close


def exposure(
    root: Path, archive: Mapping[Line, Sequence[Bar]], rates: Mapping[str, Decimal]
) -> dict[str, Decimal | Unrated]:
    """THE POUNDS THE BOOK CONTROLS PER UNDERLYING MARKET (risk.underlying_limit): each held
    line's shares at its last close and the day's rate, counted at its leverage. A market holding
    a line whose currency has no rate today is Unrated, never counted at a guessed rate."""
    held, total = book.positions(root), dict[str, Decimal | Unrated]()
    for line, bars in ((x, b) for x, b in archive.items() if x.symbol in held):
        key = line.underlying or line.symbol
        if line.currency not in rates:
            total[key] = Unrated(line.currency)
        elif not isinstance(so_far := total.get(key, Decimal(0)), Unrated):
            rate = rates[line.currency]
            total[key] = so_far + held[line.symbol] * bars[-1].close * rate * line.leverage
    return total


def fx_split(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date
) -> tuple[Decimal, Decimal, Decimal] | None:
    """BIC-04: the closed trades' gross owed to the currency, the rest of it trading, and what
    the open holdings owe the currency. None when nothing traded or a fill's day has no rate."""
    ledger, lines = book.fills(root), tuple(archive)
    kept, money = book.rates_kept(root), {line.symbol: line.currency for line in lines}
    if not ledger or any((f.day, money.get(f.symbol)) not in kept for f in ledger):
        return None
    trips = book.round_trips(root, lines)
    rate = book.pounds_per(root)
    gain = book.currency_gain(lines, trips, rate)
    last = {line.symbol: bars[-1].close for line, bars in archive.items()}
    today = all((day, m) in kept for m in set(money.values()))
    held = book.open_currency_gain(root, lines, last, day, rate) if today else Decimal(0)
    return gain, sum((t.gross for t in trips), Decimal(0)) - gain, held


def idle_interest(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, capital: Decimal, annual: Decimal
) -> Decimal | None:
    """BIC-03: what idle cash earned at the yearly rate from the first fill to day. None when
    nothing traded or a fill's day has no rate."""
    ledger, lines = book.fills(root), tuple(archive)
    kept, money = book.rates_kept(root), {line.symbol: line.currency for line in lines}
    if not ledger or any((f.day, money.get(f.symbol)) not in kept for f in ledger):
        return None
    return book.interest(root, lines, capital, annual, min(f.day for f in ledger), day)
