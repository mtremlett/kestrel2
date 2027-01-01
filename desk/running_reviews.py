"""running_reviews - WHAT HE IS TOLD OF TRADES ONCE THEIR MARKETS SHUT (desk/running_say.py
sends it): one line for each trade closed, the intraday soak's day, its costs and what
is not sold, and how many intraday tests were given bars."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, book_fills, intraday, keeper, messenger, trade_review, venues
from desk.book_fills import _priced
from desk.broker import Fill
from desk.lines import Line
from desk.orders import pennies
from desk.running_notes import DAY, SOAK_ON, VENUES, Desk
from desk.soak_record import SOAK
from desk.store_parts import Bar

REVIEW_WAIT = timedelta(days=7)  #: how long after its sale a review still waits for its closes


def _soaks(order_id: str) -> str:
    """The intraday soak rule (intraday.ZOO_RULES) whose order this is, or "" for any other."""
    name = "".join(order_id.split("-")[1:2])
    return name if name in intraday.ZOO_RULES else ""


def soak_day(root: Path, now: datetime, post: messenger.Post) -> None:
    """THE SOAK'S DAY, told once when every market of its trades of today, and of the lines it
    still holds that trade today, has shut: how many trades closed, a machinery test's whole cost,
    go flat's sale too, the stamp duty within it, and each line held. A day its markets are shut,
    or with no soak fill and nothing held, says nothing."""
    today = venues.uk_time(now).date()
    parts, net, closed = _soak_book(book.fills(root))
    dealt = [part for part in parts if part[0].day == today]
    held = {line for (line, _), n in net.items() if n > 0}
    if not dealt and not held:
        return
    lines = intraday.zoo_lines()
    price = _priced(root, lines, [f for f, _, _ in dealt])  #: a line not the soak's is refused
    venue = {line.symbol: line.venue for line in lines}
    if unknown := held - venue.keys():
        raise ValueError(f"the soak holds lines that are not its own: {sorted(unknown)}")
    traded = {venue[f.symbol] for f, _, _ in dealt}
    traded |= {v for v in (venue[s] for s in held) if venues.sessions(v, today, today)}
    if not traded or any(now < venues.hours(v, today).auction for v in traded):
        return
    costs = [p[1] if (p := price(f, n)) else None for f, n, _ in dealt]
    cost = "cost and stamp duty not known: a rate is owed"
    if not dealt:
        cost = "nothing dealt today"
    elif all(costs):
        total = pennies(sum((c.total for c in costs if c), Decimal(0)))
        duty = pennies(sum((c.uk_taxes for c in costs if c), Decimal(0)))
        cost = f"cost £{total}, stamp duty {f'£{duty}' if duty else 'nil'}"
    used = len({name for _, _, name in dealt})
    head = f"🧪 Machinery test, not evidence. Soak strategies traded: {used}; "
    head += f"trades closed: {closed.count(today)}; {cost}; "
    messenger.send(root, now, f"soak {today}", head + _unsold(net, 199 - len(head)), post)


def soak_ran(root: Path, now: datetime, post: messenger.Post) -> None:
    """Told once when every market open today has shut: how many different intraday tests the
    day's record (desk/soak_record.py) holds, of the five asked for, and each asked span none ran
    on. Silent on a day no market opens, when all is met, and with the soak off before a record
    was ever kept."""
    today = venues.uk_time(now).date()
    opened = [v for v in VENUES if venues.sessions(v, today, today)]
    if not opened or any(now < venues.hours(v, today).auction for v in opened):
        return
    kept = (root / SOAK).exists()
    if not kept and not (root / SOAK_ON).exists():
        return
    ran = list[tuple[str, str]]()
    if kept:
        with (root / SOAK).open(encoding="utf-8") as lines:
            rows = (line.rstrip("\n").split(",") for line in lines)
            ran = [(name, span) for day, name, span in rows if day == today.isoformat()]
    tests = len({name for name, _ in ran})
    spans = {span for _, span in ran}
    none = [said for said, kept in (("1m", "1m"), ("5m", "5m"), ("1h", "60m")) if kept not in spans]
    if tests < 5 or none:
        words = f"🧪 Machinery test, not evidence. Intraday tests given bars today: {tests} of 5"
        words += f"; none on {', '.join(none)}" if none else ""
        messenger.send(root, now, f"soak ran {today}", words, post)


def _soak_book(
    ledger: Sequence[Fill],
) -> tuple[list[tuple[Fill, int, str]], dict[tuple[str, str], int], list[date]]:
    """Each fill of the soak's shares, with how many were a rule's and the rule, what each rule
    still holds of each line, and the day of each trade closed. A sale under no soak rule's name
    (go flat's) sold the soak's shares as far as fewer are left, on the line or on the zoo's
    side of it, than its rules held."""
    parts, net = list[tuple[Fill, int, str]](), dict[tuple[str, str], int]()
    shares, zoo, closed = dict[str, int](), dict[str, int](), list[date]()
    for f in ledger:
        line, q = f.symbol, f.quantity
        shares[line] = shares.get(line, 0) + q
        side = q if book.side_of(f.order_id) is book.Side.ZOO else 0
        zoo[line] = min(zoo.get(line, 0) + side, shares[line])
        if name := _soaks(f.order_id):
            before = net.get((line, name), 0)
            net[line, name] = before + q
            closed += [f.day] * (before > 0 >= before + q)
            parts.append((f, abs(q), name))
            continue
        held = {key: n for key, n in net.items() if key[0] == line and n > 0}
        gone = min(-q, sum(held.values()) - max(zoo[line], 0))
        for key, n in held.items():
            if (took := min(n, gone)) > 0:
                net[key], gone = n - took, gone - took
                parts.append((f, took, key[1]))
                closed += [f.day] * (took == n)
    return parts, net, closed


def _unsold(net: Mapping[tuple[str, str], int], room: int) -> str:
    """Each line a soak rule still holds, with the rule, as many as fit in room and the rest
    counted; "all flat" for none."""
    held = [f"{line} ({name})" for (line, name), n in net.items() if n > 0]
    if not held:
        return "all flat"
    for shown in range(len(held), -1, -1):
        more = f" +{len(held) - shown} more held" if shown < len(held) else ""
        words = f"not sold: {', '.join(held[:shown])}{more}"
        if len(words) <= room:
            break
    return words


def _held_to(desk: Desk, sold: date) -> dict[str, tuple[Line, Sequence[Bar]]]:
    """Each line's saved bars to the day of a sale, by symbol; none while that day's closes are not
    yet held (the day's record notes it). A later day's close still missing holds up no review."""
    try:  #: the door gives the days before the one it is asked
        return {k.symbol: (k, v) for k, v in desk.held(sold + DAY)[0].items()}
    except keeper.Stale:
        return {}


def closed_review(desk: Desk, now: datetime, post: messenger.Post) -> None:
    """One message for each trade closed in the week to today: the lowest and highest price it
    stood at from the day it was bought to the day it was sold, read from the daily bars once its
    venue has shut and the bar of the day of the sale is in, that day or a later one (held is
    every line's saved bars, held or not). Each goes under its own name (the sale's id), so once;
    read as a tell, so a fault is the step's, not the others' lost."""
    today = venues.uk_time(now).date()
    held = dict[date, dict[str, tuple[Line, Sequence[Bar]]]]()
    for fill, buy, start in trade_review.closed(book.fills(desk.root)):
        if not today - REVIEW_WAIT <= fill.day <= today:
            continue
        if fill.day not in held:
            held[fill.day] = _held_to(desk, fill.day)
        lines = held[fill.day]
        if fill.symbol not in lines:
            continue  #: no saved bars for it, or not yet held: nothing to review from yet
        line, series = lines[fill.symbol]
        seen = [b for b in series if start <= b.day <= fill.day]
        shut = now >= venues.hours(line.venue, fill.day).auction + keeper.HELD
        if not shut or not any(b.day == fill.day for b in seen):
            continue  #: waits at a later step for that day's whole bar: told once, never revised
        words = f"lowest {min(b.low for b in seen)}, highest {max(b.high for b in seen)}"
        line_ = trade_review.judged(desk.root, fill, buy)
        rule = "its rule's days and size are not known"
        if line_:
            owed = "the sale's cost" if line_.buy_cost_checked else "cost"
            rule = trade_review.told(line_).split(": ", 1)[1] + f"; {owed} and limits not checked"
        words += f"; {rule}"
        text = f"🔎 {fill.symbol} closed, bought {start:%d %b}, sold {fill.day:%d %b}: {words}"
        name = f"review {fill.symbol} {book._revision(fill.execution_id)[0]}"
        if (side := book_fills.side_of(buy.order_id)) is not book_fills.side_of(fill.order_id):
            name += f" {side.value}"  #: one sale closed two sides' trades: each is told
        messenger.send(desk.root, now, name, text, post)
