"""day_money - WHAT THE BOOK IS WORTH, HOW HOT, AND HOW MUCH IT CONTROLS per underlying market,
each read from the saved bars and the ledger at a day's end."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, store_parts, venues
from desk.broker import Fill
from desk.lines import YARDSTICK, Line
from desk.orders import Charges, is_zoo, pennies
from desk.store import Bar

NO_CLOSE_OWED = ": no close owed"  #: no comma: the record is a comma file; one home for the wording


class CloseOwed(ValueError):
    """A held line's close is owed: a session of its venue since its newest bar, not suspended."""


def is_owed(mismatch: str) -> bool:
    """Whether a record's mismatch names a line owed its close (not a book that differs)."""
    return mismatch.endswith(NO_CLOSE_OWED)


def worth(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    upto: date,
    held: Mapping[str, int] | None = None,
) -> tuple[Decimal, tuple[str, ...]]:
    """What the lines held at a day's end that have their close were worth, in pounds: each at
    its close then, at the rate kept for that very day. A held line owed its close is named
    (NO_CLOSE_OWED) and left out, never priced by an older bar: the day's profit is withheld, and
    the next record opens from the last that carried one. A missing rate still stops the day.
    held: the shares to price, the whole book's by default."""
    lines, priced, refused = {line.symbol: line for line in archive}, [], []
    for s, shares in (book.positions(root, upto) if held is None else held).items():
        rate = book.rate(root, lines[s].currency, upto)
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
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    day: date,
    capital: tuple[Decimal, Decimal],
    last: tuple[date, int],
    withheld: bool,
) -> tuple[Decimal | None, Decimal | None, Decimal | None, Decimal | None]:
    """WHAT A RECORD KEEPS BESIDE ITS PROFIT, each to the penny: the heat, the currency's gain
    (BIC-04), the idle interest (BIC-03: capital and the yearly rate) and the zoo's part of the
    profit (last: the record it carries on from, its day and its count), none if withheld."""
    split = fx_split(root, archive, day)
    earned = idle_interest(root, archive, day, *capital)
    zoo = None if withheld else pennies(zoo_day(root, archive, day, *last))
    fx = None if split is None else pennies(split[0] + split[2])
    return heat(root, archive, day), fx, None if earned is None else pennies(earned), zoo


def zoo_day(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, since: date, counted: int
) -> Decimal:
    """THE ZOO'S PART OF A RECORD'S PROFIT (his 22 Nov ruling, the zoo stands apart): its holdings'
    change in worth since the record before (as that record counted them), plus its cash, less
    its costs, over the very fills the whole book's day counts: the round trips closed AND the
    buys still open. One pricing path, the book's (worth, book.dealt's own pricing)."""
    ledger, lines = book.fills(root), tuple(archive)
    owned = _zoo_part(ledger)
    old = [o for f, o in zip(ledger, owned, strict=True) if f.day <= since]
    fresh = old[counted:] + [o for f, o in zip(ledger, owned, strict=True) if since < f.day <= day]
    mine = [f for f in fresh if f is not None]
    cash, costs = book._moved(  # noqa: SLF001 - the book's one pricing of a fill, for the zoo's fills
        book._priced(root, lines, mine),  # noqa: SLF001
        mine,
        Decimal(0),
        Charges(*(Decimal(0),) * 5),
    )
    then = _zoo_held(old[:counted])
    now = _zoo_held([o for f, o in zip(ledger, owned, strict=True) if f.day <= day])
    return (
        worth(root, archive, day, now)[0]
        - worth(root, archive, since, then)[0]
        + cash
        - costs.total
    )


def _zoo_part(ledger: Sequence[Fill]) -> list[Fill | None]:
    """Each fill's zoo part, the ledger's order kept: a buy under a zoo id is the zoo's; a sale is
    the zoo's for the shares it closes of the zoo's lots, oldest first, whoever named the sale
    (go flat's, a stop's): the owner of the shares, never the sale's own id."""
    lots, parts = dict[str, list[list[int]]](), list[Fill | None]()
    for f in ledger:
        queue = lots.setdefault(f.symbol, [])
        if f.quantity > 0:
            queue.append([f.quantity, int(is_zoo(f.order_id))])
            parts.append(f if is_zoo(f.order_id) else None)
            continue
        left, mine = -f.quantity, 0
        while left and queue:
            take = min(left, queue[0][0])
            mine += take * queue[0][1]
            left, queue[0][0] = left - take, queue[0][0] - take
            if not queue[0][0]:
                queue.pop(0)
        parts.append(replace(f, quantity=-mine) if mine else None)
    return parts


def _zoo_held(parts: Sequence[Fill | None]) -> dict[str, int]:
    """The shares the zoo's own parts of fills hold, line by line."""
    held = dict[str, int]()
    for f in (f for f in parts if f is not None):
        held[f.symbol] = held.get(f.symbol, 0) + f.quantity
    return {s: n for s, n in held.items() if n}


def heat(root: Path, archive: Mapping[Line, Sequence[Bar]], upto: date) -> Decimal | None:
    """The book's heat at a day's end, in pounds: each held line's shares times the larger of
    what falls from its newest buy's price to the stop kept for it, and the worst overnight
    gap down (a close to the next open) in its bars since that buy, at the day's rate. None
    if a held line's stop level was never kept: the heat is then not known."""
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
        heat += shares * fall * book.rate(root, line.currency, upto)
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
) -> dict[str, Decimal]:
    """THE POUNDS THE BOOK CONTROLS PER UNDERLYING MARKET (risk.underlying_limit): each held
    line's shares at its last close and the day's rate, counted at its leverage."""
    held, total = book.positions(root), dict[str, Decimal]()
    for line, bars in archive.items():
        if line.symbol in held:
            key = line.underlying or line.symbol
            value = held[line.symbol] * bars[-1].close * rates[line.currency] * line.leverage
            total[key] = total.get(key, Decimal(0)) + value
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
