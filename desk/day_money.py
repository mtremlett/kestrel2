"""day_money - WHAT THE BOOK IS WORTH, HOW HOT, AND HOW MUCH IT CONTROLS per underlying market,
each read from the saved bars and the ledger at a day's end."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, book_fills, store_parts, venues
from desk.broker import Fill
from desk.lines import LINES, YARDSTICK, Line
from desk.orders import pennies
from desk.risk import Unrated
from desk.store import Bar

NO_CLOSE_OWED = ": no close owed"  #: no comma: the record is a comma file; one home for the wording
NO_RATE_OWED = ": no rate in pounds owed"  #: its currency's rate missing for the day, one home
LEFT_LINES = ": not in LINES"  #: a line held that has left LINES: a fault, never owed (is_owed)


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
    rate: book.Rate,
    only: book.Side | None = None,
    counted: int | None = None,
) -> tuple[Decimal, tuple[str, ...]]:
    """What the lines held at a day's end that have their close were worth, in pounds: each at
    its close then, at the caller's rate for that very day. A held line owed its close is named
    (NO_CLOSE_OWED) and left out, never priced by an older bar: the day's profit is withheld, and
    the next record opens from the last that carried one. A held line with no rate kept for the
    day is named alike (NO_RATE_OWED), never priced at a guessed rate, and the day goes on (5 Dec,
    pattern 20). A held line that has left LINES is named (LEFT_LINES), never looked up
    (book_fills.given). Of one side's lines alone if only names it, and of the fills a record
    counted."""
    (held, gone), owner = (
        book_fills.given(root, archive, upto, counted),
        book.owners(root, upto, counted),
    )
    mine = {
        s
        for s in (*gone, *(x.symbol for x in held))
        if only in (None, owner.get(s, book.Side.DESK))
    }
    priced, refused = [], [s + LEFT_LINES for s in gone if s in mine]
    for line, shares in ((x, n) for x, n in held.items() if x.symbol in mine):
        try:
            pounds = rate(line.currency, upto)
        except ValueError:  #: the rate's own word: none for that day, carried or not
            refused.append(line.symbol + NO_RATE_OWED)
            continue
        try:
            priced.append(shares * close(archive, line, upto) * pounds)
        except CloseOwed:
            refused.append(line.symbol + NO_CLOSE_OWED)
    return sum(priced, Decimal(0)), tuple(refused)


def market(
    archive: Mapping[Line, Sequence[Bar]], capital: Decimal, since: date, day: date
) -> Decimal:
    """What the capital would have earned simply holding the yardstick from since to day."""
    return pennies(
        capital * (close(archive, YARDSTICK, day) / close(archive, YARDSTICK, since) - 1)
    )


def beside(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    rate: book.Rate,
    capital: Decimal,
    banked: Sequence[tuple[date, Decimal]],
) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    """WHAT A RECORD KEEPS BESIDE ITS PROFIT, each to the penny: the heat, the currency's gain
    (BIC-04) and the idle interest (BIC-03: kept_interest at the Bank Rates kept), at the
    caller's rate."""
    split = fx_split(root, archive, day, rate)
    earned = kept_interest(root, archive, day, rate, capital, banked)
    fx = None if split is None else pennies(split[0] + split[2])
    return heat(root, archive, day, rate), fx, None if earned is None else pennies(earned)


def heat(
    root: Path, archive: Mapping[Line, Sequence[Bar]], upto: date, rate: book.Rate
) -> Decimal | None:
    """The book's heat at a day's end, in pounds: each held line's shares times the larger of
    what falls from its newest buy's price to the stop kept for it, and the worst overnight
    gap down (a close to the next open) in its bars since that buy, at the caller's rate. None
    if a held line has left LINES (book_fills.given), its stop level was never kept or it has no
    rate for the day: not known, never a guess that leaves it out."""
    (held, gone), kept = book_fills.given(root, archive, upto), book.levels(root)
    if gone:
        return None
    buys = {f.symbol: f for f in book.fills(root) if f.quantity > 0 and f.day <= upto}
    heat = Decimal(0)
    for line, shares in held.items():
        buy = buys[line.symbol]
        if (stop := kept.get(f"{buy.order_id}-stop")) is None:
            return None
        saved = archive[line]
        bars = saved[
            store_parts.upto(saved, buy.day - timedelta(days=1)) : store_parts.upto(saved, upto)
        ]
        gaps = (before.close - after.open for before, after in zip(bars, bars[1:], strict=False))
        fall = max(buy.price - stop, *gaps, Decimal(0))
        try:
            heat += shares * fall * rate(line.currency, upto)
        except ValueError:  #: the rate's own word: none for that day, so not known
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
    line's shares at its last close and the day's rate, counted at its leverage; one with no bars
    in the round (another venue's) at its newest fill's price (RB-1004). A market holding a line
    whose currency has no rate today is Unrated, never counted at a guessed rate. A line that has
    left LINES is not looked up: the day's record names it (LEFT_LINES)."""
    held, total = book.positions(root), dict[str, Decimal | Unrated]()
    known = {x.symbol: x for x in (*LINES, *archive)}  #: the round's own Line over LINES'
    paid = {f.symbol: f.price for f in sorted(book.fills(root), key=lambda f: f.day)}
    for line in (known[s] for s in held if s in known):
        key, bars = line.underlying or line.symbol, archive.get(line)
        if line.currency not in rates:
            total[key] = Unrated(line.currency)
        elif not isinstance(so_far := total.get(key, Decimal(0)), Unrated):
            price = bars[-1].close if bars else paid[line.symbol]
            total[key] = so_far + held[line.symbol] * price * rates[line.currency] * line.leverage
    return total


def fx_split(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, rate: book.Rate
) -> tuple[Decimal, Decimal, Decimal] | None:
    """BIC-04: the closed trades' gross owed to the currency, the rest of it trading, and what
    the open holdings owe the currency, at the caller's rate. None when nothing traded or a
    fill's day has no rate, or a line held at the day's end is owed its close (day_money.close):
    not known, never priced at an older bar."""
    ledger, lines = book.fills(root), tuple(archive)
    if not _all_rated(root, rate, lines, ledger):
        return None
    held_then = book.positions(root, day)
    try:
        last = {x.symbol: close(archive, x, day) for x in lines if x.symbol in held_then}
    except CloseOwed:
        return None
    trips = book.round_trips(root, lines)
    gain = book.currency_gain(lines, trips, rate)
    today = _rated(rate, {(line.currency, day) for line in lines})
    held = book.open_currency_gain(root, lines, last, day, rate) if today else Decimal(0)
    return gain, sum((t.gross for t in trips), Decimal(0)) - gain, held


def idle_interest(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    rate: book.Rate,
    capital: Decimal,
    annual: Decimal,
) -> Decimal | None:
    """BIC-03: what idle cash earned at the yearly rate from the first fill to day. None when
    nothing traded or a fill's day has no rate from the caller's."""
    ledger, lines = book.fills(root), tuple(archive)
    if not _all_rated(root, rate, lines, ledger):
        return None
    return book.interest(root, lines, capital, annual, min(f.day for f in ledger), day)


def kept_interest(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    rate: book.Rate,
    capital: Decimal,
    kept: Sequence[tuple[date, Decimal]],
) -> Decimal | None:
    """BIC-03: what idle cash earned from the first fill to day, each stretch at the Bank Rate
    kept for it (from its date, oldest first); the one sum the record keeps and he is told. None
    with no Bank Rate kept, nothing traded or a fill's day unrated: never an assumed rate."""
    if not kept or idle_interest(root, archive, day, rate, capital, Decimal(0)) is None:
        return None
    lines, start = tuple(archive), max(min(f.day for f in book.fills(root)), kept[0][0])
    ends = [k[0] - timedelta(days=1) for k in kept[1:]] + [day]
    return sum(
        (
            book.interest(root, lines, capital, r, max(start, d), end)
            for (d, r), end in zip(kept, ends, strict=True)
            if end >= max(start, d)
        ),
        Decimal(0),
    )


def _all_rated(
    root: Path, rate: book.Rate, lines: tuple[Line, ...], ledger: Sequence[Fill]
) -> bool:
    """Whether something traded, each fill of a line given, and every fill's day has its rate: the
    caller's, and the one the book still prices its trips and interest by (book._unrated) until
    it takes the rate too. Each (currency, day) is asked once: a day's work stays flat."""
    money = {line.symbol: line.currency for line in lines}
    if not ledger or not {f.symbol for f in ledger} <= money.keys() or book._unrated(root, lines):
        return False
    return _rated(rate, {(money[f.symbol], f.day) for f in ledger})


def _rated(rate: book.Rate, asked: Iterable[tuple[str, date]]) -> bool:
    """Whether the rate answers each (currency, day) asked: its ValueError is a day with none."""
    try:
        for currency, on in asked:
            rate(currency, on)
    except ValueError:  #: the rate's own word: none for that day, so not known
        return False
    return True
