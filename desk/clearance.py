"""clearance - THE DAY'S CHECK, AND NO ORDER WITHOUT IT. Every day, and before any order, the
paper account is read through the one door (desk/paper.py) and set against the desk's book:
what it holds, and every order resting on it (the desk's own stops told from anyone else's,
desk/reports.py): each line held is under a stop of the desk's own for exactly its shares,
nothing else rests there, and every difference is named in words. Each check goes on the
desk's record, dated: begun, then what it found. `require` refuses an order unless the
newest check was begun today (UTC), came back, and named nothing."""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType

from desk import book, listing, paper, reports
from desk import conformance_tape as tape
from desk.lines import TRADED, Line
from desk.listing import Listing, Unlisted
from desk.orders import Refused
from desk.paper import Account, Resting

CHECKS = "checks.csv"
COLUMNS = ("at", "result", "found")
BESIDE, CONFORMANCE = (
    "conformance",
    ("223", "232"),
)  #: its folder; its client ids, London's, the US's
BEGUN, CLEAN, DIFFERS = "begun", "clean", "differs"  #: a check's result, as the record words it
NOT_OURS = "not the desk's own"  #: how a finding words an order of anyone else's: the account's
#: the other order test's stop: still not ours, but it parks its own line alone
THEIR_TEST = f"the other order test's stop, {NOT_OURS}"
#: how a finding words an own order on a held line the broker does not list for the desk
ADRIFT = "the desk's own, on no line the broker lists for it: what it protects is not known"
WORKING = frozenset({"MKT", "LMT"})  #: the kinds of own order that wait for a fill, not a stop


def _utc(moment: datetime) -> datetime:
    if moment.utcoffset() != timedelta(0):
        raise ValueError(f"{moment} is no moment in UTC: the day's check is dated in UTC alone")
    return moment


@dataclass(frozen=True)
class Check:
    """One run of the day's check, as the record keeps it."""

    at: datetime  #: when it was begun, in UTC
    #: Every difference it named (none: the account is the desk's book); None until it comes back.
    found: tuple[str, ...] | None

    def __post_init__(self) -> None:
        _utc(self.at)

    def row(self) -> tuple[str, ...]:
        """As the record keeps it: the moment, the result in a word, each difference."""
        result = BEGUN if self.found is None else DIFFERS if self.found else CLEAN
        return (self.at.isoformat(), result, *(self.found or ()))


def differences(
    account: Account,
    listings: Mapping[str, Listing | Unlisted],
    held: Mapping[str, int],
    lines: Iterable[Line],
    door: paper.Door,
    beside: Mapping[str, int] = MappingProxyType({}),
    settling: frozenset[str] = frozenset(),
    owners: Mapping[str, book.Side] = MappingProxyType({}),
    mid_run: str | None = None,
    levels: Mapping[str, Decimal] = MappingProxyType({}),
) -> tuple[str, ...]:
    """Every way the paper account is not the desk's book, each named in words; none, and
    nothing but the desk trades it and each line held is under the desk's own stop. held is
    the book (book.positions); listings, each line as the broker lists it now. First the
    holdings (paper.differences). Then the desk's own resting stops, by one rule
    (book.differences): a stop is for exactly the shares held, so none, other shares and two
    are each named. Then every other order: the desk's own that is no stop, and anyone else's.
    beside is the conformance desk's share by its ledger: added to the book's; its stops for
    that share are left out. A share its ledger lacks, or any other order of its, is named.
    settling: the conformance door's own held lines, sold whole next once its stops there are
    cancelled, so none is set against them (_ours; 17 Dec, 49 runs refused); another client's
    order is still named. owners is each line's side (book.owners): a holding gap names each
    side's shares, laid at one book's door. mid_run: a conformance run going (no end mark on its
    tape): its orders resting now are the run's, no difference; once it ends, named. An own
    order on no line the broker lists (_adrift) is named on its line, its protection unknown."""
    sums = {s: held.get(s, 0) + beside.get(s, 0) for s in held.keys() | beside.keys()}
    gaps = paper.differences(account, sums, lines)
    holdings = tuple(_by_book(f, held, owners, beside) for f in gaps)
    ours = tuple(o for o in account.orders if _ours(o, beside, mid_run, settling, door))
    told = reports.orders(ours, listings, door, zoo=True)
    adrift = _adrift(ours, listings, door, sums)
    settled = tuple(o for o in told.unsettled if o not in adrift)
    stops_by_side = _by_side(ours, listings, door)
    stopped = {name for name, _ in stops_by_side}
    waiting = _waiting(settled, stops_by_side, held)
    unsaid = settling | {o.symbol for o in adrift}  #: lines not said to be under no stop
    kept = {  # a short line has no sell stop to name: its holding was compared signed above
        s: n + waiting.get(s, 0)
        for s, n in held.items()
        if n > 0 and (s not in unsaid or s in stopped)
    }
    stops = paper.named(kept, stops_by_side, "the desk's own stop resting at the broker is for")
    idle = (
        _order(o, "the desk's own, and no stop the broker is holding")
        for o in settled
        if not (_working(o) and o.symbol in waiting)
    )
    others = _unowned(adrift, told.others, held, door)
    return (*holdings, *stops, *_off_level(ours, listings, levels), *idle, *others)


def _unowned(
    adrift: Iterable[Resting],
    others: Iterable[Resting],
    held: Mapping[str, int],
    door: paper.Door,
) -> tuple[str, ...]:
    """Each order on no line the broker lists, then each of anyone else's, in words."""
    theirs = (_order(o, THEIR_TEST if _other_test(o, held, door) else NOT_OURS) for o in others)
    return (*(_order(o, ADRIFT) for o in adrift), *theirs)


def _off_level(
    ours: Iterable[Resting],
    listings: Mapping[str, Listing | Unlisted],
    levels: Mapping[str, Decimal],
) -> tuple[str, ...]:
    """Each desk's own resting stop whose level is not the one the desk kept for it (by its
    reference), the kept level first rounded onto the broker's price step and unit; a stop the
    desk kept no level for is not judged. Both levels are named, as the broker states them."""
    found: list[str] = []
    for order in ours:
        if not (reports.stop_to_sell(order) and order.state in reports.HELD):
            continue
        if order.level is None or order.ref not in levels:
            continue
        listed = next(
            (
                x
                for x in listings.values()
                if isinstance(x, Listing) and x.contract == order.contract
            ),
            None,
        )
        if listed is None:
            continue
        want = listed.floor(levels[order.ref])
        if order.level != want:
            found.append(
                f"{order.symbol}: the desk's own stop resting at the broker is at {order.level}, "
                f"the level the desk kept is {want} ({order.ref})"
            )
    return tuple(found)


def _adrift(
    ours: Iterable[Resting],
    listings: Mapping[str, Listing | Unlisted],
    door: paper.Door,
    sums: Mapping[str, int],
) -> tuple[Resting, ...]:
    """The desk's own orders on no line the broker lists for it (reports.adrift), each on a line
    the book holds (sums). One on any other is raised: the desk cannot say whose it is."""
    adrift = reports.adrift(ours, listings, door)
    if lost := [o for o in adrift if not sums.get(o.symbol)]:
        raise ValueError(f"the desk's own, on no line the broker lists for it or it holds: {lost}")
    return adrift


def _by_book(
    finding: str,
    held: Mapping[str, int],
    owners: Mapping[str, book.Side],
    beside: Mapping[str, int],
) -> str:
    """A holding finding with each side's shares of its line beside it: all the book holds lies
    with the line's one owner (book.owners, its opening buy's side; a sale is its holder's), none
    with the others; then the conformance desk's when its ledger holds some. A line neither holds
    keeps its words; a held line no side owns is raised, never laid at a guessed door."""
    symbol = line_of(finding)
    if symbol is None or (not held.get(symbol) and symbol not in beside):
        return finding
    if held.get(symbol) and symbol not in owners:
        raise ValueError(f"{symbol}: the book holds {held[symbol]} and no side owns the line")
    each = [f"{s.value} {held.get(symbol, 0) if owners.get(symbol) == s else 0}" for s in book.Side]
    there = [f"{BESIDE} {beside[symbol]}"] if symbol in beside else []
    return f"{finding}; {', '.join((*each, *there))}"


def _working(order: Resting) -> bool:
    """An own order the broker is holding for a fill: a buy or sell at the market or a limit."""
    return order.state in reports.HELD and order.kind in WORKING and order.action in ("BUY", "SELL")


def _waiting(
    unsettled: Iterable[Resting], stops: Iterable[tuple[str, Decimal]], held: Mapping[str, int]
) -> dict[str, int]:
    """The shares the desk's own waiting orders will add (buys less sells), for each line whose
    resting stop is already sized for them: the book plus those shares equal the stop, so the
    order and its stop are consistent, and neither is a difference (7 Dec, VHYG: a market buy of 1
    waiting for the open, its stop for 25 against a book of 24). A line whose stop is not so
    sized is left out, and its waiting order is named as ever."""
    net: dict[str, int] = {}
    for order in filter(_working, unsettled):
        change = int(order.left) * (1 if order.action == "BUY" else -1)
        net[order.symbol] = net.get(order.symbol, 0) + change
    given: dict[str, Decimal] = {}
    for name, shares in stops:
        given[name] = given.get(name, Decimal(0)) + shares
    return {s: n for s, n in net.items() if s in held and given.get(s) == held[s] + n}


def line_of(finding: str) -> str | None:
    """The line a finding names (its first word, the symbol); None for an order of anyone
    else's, which is the account's, not any one line's: save the other order test's stop."""
    wide = finding.endswith(NOT_OURS) and not finding.endswith(THEIR_TEST)
    return None if wide else finding.partition(":")[0].split()[0]


def account_wide(found: Iterable[str]) -> tuple[str, ...]:
    """The findings that stop the whole desk: an order that is not the desk's own. Every other
    finding names a line, and parks that line alone (require)."""
    return tuple(f for f in found if line_of(f) is None)


def _by_side(
    ours: Iterable[Resting], listings: Mapping[str, Listing | Unlisted], door: paper.Door
) -> list[tuple[str, Decimal]]:
    """The desk's own stops as entries: the desk's and the zoo's stop of one line are its
    two sides, summed to one entry; two stops of one client stay two entries, a fault."""
    sides: dict[str, list[Resting]] = {}
    for o in ours:
        sides.setdefault(o.client, []).append(o)
    entries: list[tuple[str, Decimal]] = []
    summed: dict[str, Decimal] = {}
    for orders in sides.values():
        mine = reports.orders(orders, listings, door, zoo=True).stops
        for name, shares in mine:
            if sum(1 for n, _ in mine if n == name) > 1:
                entries.append((name, shares))
            else:
                summed[name] = summed.get(name, Decimal(0)) + shares
    return [*entries, *summed.items()]


def _ours(
    o: Resting,
    beside: Mapping[str, int],
    mid_run: str | None,
    settling: frozenset[str],
    door: paper.Door,
) -> bool:
    """An order the check sets against the book: not the conformance desk's beside, not a
    running run's, and no sell stop of the door's own on a line it settles next (the settling
    sale cancels that first, conformance_parts.settle, so its size is the sale's)."""
    stop = (o.action, o.kind) == ("SELL", "STP")
    selling = stop and o.client == str(door.client) and o.symbol in settling
    return not (_its_stop(o, beside) or o.client == mid_run or selling)


def _other_test(o: Resting, held: Mapping[str, int], door: paper.Door) -> bool:
    """At an order test's door, a stop of the other's, within the book the two share."""
    mine = str(door.client)
    return mine in CONFORMANCE and o.client != mine and _its_stop(o, held)


def _its_stop(o: Resting, beside: Mapping[str, int]) -> bool:
    """A sell stop of the conformance desk's, for no more than its ledger holds of the line."""
    stop = (o.action, o.kind) == ("SELL", "STP") and o.client in CONFORMANCE
    return stop and o.shares <= beside.get(o.symbol, 0)


def _order(order: Resting, whose: str) -> str:
    return (
        f"{order.symbol}: an order resting at the broker to {order.action} {order.shares} "
        f"({order.kind}, {order.state}, the broker's id {order.broker_id}, "
        f"client {order.client}), {whose}"
    )


def checks(root: Path) -> tuple[Check, ...]:
    """The record of the day's checks, oldest first. No record: never checked; one not as the
    desk writes it, row for row and in order, is an error, never a clean day."""
    path = root / CHECKS
    if not path.exists():
        return ()
    with path.open(newline="", encoding="utf-8") as record:
        rows = list(csv.reader(record))
    if rows[:1] != [list(COLUMNS)]:
        raise ValueError(f"{path}: not the record of the day's checks, so nothing is sent")
    return _ordered(path, tuple(_check(path, row) for row in rows[1:]))


def _ordered(path: Path, record: tuple[Check, ...]) -> tuple[Check, ...]:
    """A record in the order made, its last the newest; or an error."""
    for earlier, later in pairwise(record):
        if earlier.at > later.at:
            raise ValueError(
                f"{path}: a check at {later.at} follows one at {earlier.at}: not the order "
                "made (a clock gone back?), so nothing is sent"
            )
    return record


def _check(path: Path, row: list[str]) -> Check:
    found = None if row[1:] == [BEGUN] else tuple(row[2:])
    try:
        check = Check(datetime.fromisoformat("".join(row[:1])), found)
    except ValueError as fault:
        raise ValueError(f"{path}: {row} is no check of the desk's: {fault}") from fault
    if list(check.row()) != row:
        raise ValueError(f"{path}: {row} is no check of the desk's, so nothing is sent")
    return check


def check(root: Path, now: datetime, door: paper.Door) -> Check:
    """THE DAY'S CHECK, run every day and before any order: each of the desk's lines as the
    broker lists it now, then the account, read through the one door and set against the
    desk's book (its ledger brought up to date first); the door says who asks. It is on the
    record as begun before anything is asked, then as what it found; a reading that stops is
    raised and leaves it begun, as does a record changed under it (another check ran beside)."""
    begun = Check(now, None)
    _keep(root, (*checks(root), begun))
    listings = listing.kept(root, now, TRADED, door)
    theirs = book.positions(root.parent / BESIDE) if door.client == paper.DESK else {}
    held = {**book.positions(root), **{s: n for s, n in book.summed(root).items() if n < 0}}
    settling = frozenset(held) if str(door.client) in CONFORMANCE else frozenset()
    account = paper.read(door)
    market = tape.running(root.parent / BESIDE, now) if door.client == paper.DESK else None
    going = dict(zip(tape.MARKETS, CONFORMANCE, strict=True)).get(market or "")
    found = differences(
        account,
        listings,
        held,
        TRADED,
        door,
        theirs,
        settling,
        book.owners(root),
        going,
        book.levels(root),
    )
    record = checks(root)
    if record[-1:] != (begun,):
        raise ValueError(f"{root / CHECKS}: another check ran beside the one begun at {now}")
    done = replace(begun, found=found)
    _keep(root, (*record[:-1], done))
    return done


def _keep(root: Path, record: tuple[Check, ...]) -> None:
    path = root / CHECKS
    book._write(path, [COLUMNS, *(check.row() for check in _ordered(path, record))])


def require(root: Path, now: datetime, order_id: str, symbol: str | None = None) -> None:
    """Asked before an order goes: Refused, in the check's own words, unless the newest check
    was begun today (UTC), came back, and named nothing: or, for an order of the line symbol,
    nothing of that line's nor of the account's (one line's findings park that line alone)."""
    today, record = _utc(now).date(), checks(root)
    last = record[-1] if record else None
    if last is None or last.at.date() != today:
        why = f"the paper account has not been checked today, {today}"
    elif last.found is None:
        why = f"the check begun at {last.at:%H:%M} UTC today has not come back"
    elif named := [f for f in last.found if symbol is None or line_of(f) in (None, symbol)]:
        why = f"the check at {last.at:%H:%M} UTC today named: {'; '.join(named)}"
    else:
        return
    raise Refused(f"{order_id}: not sent, {why}")
