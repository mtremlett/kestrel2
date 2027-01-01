"""conformance - THE CONFORMANCE TRADES, AS A COMMAND (his request, 14 November 2026):

    python -m desk.conformance --conformance london|us [--soak]   (desk.paper still runs it too)
One run for each market, in its hours, on the PAPER account, beside the desk's own book:
the real broker is given the orders the desk's day will give it, through the desk's own send
path (book.send), and each real result is recorded beside the pretend broker's
(broker.Pretend) in `conformance` under the folder the environment names (KESTREL2_DATA).
It is A DESK OF ITS OWN, with a record and a client id of its own (CLIENT): whose an order
or a fill is, is told by the client that placed it, so neither desk takes the other's fills
into its ledger or cancels its orders.

THE STEPS (`_steps`), on the venue's line whose turn it is (conformance_parts._turn): a
refusal (one share of a line the instrument master says no retail customer may buy, which the
desk's gate, day._buy, refuses before it leaves: R-PAPER-14; Monday's tape, 16
November, is the record of the real broker's rejection, "Rejected: no retail trading", and no
order is sent to observe it again); a market buy of one share, its stop resting; its sale, the
stop cancelled first (R-MONEY-17: no sale goes while a stop rests); a second buy of one share
(never the desk's size: O661, 22 December); that buy's stop made to sell
(the real one is put above the market, `_raised`, so IBKR fills it as a stop; the pretend one is
priced from that fill); and the account left as found. Each step's two sides must name the SAME
action, judged on fills and holdings (a stop fill against a stop fill); the broker's status words
("Cancelled by Trader": the run's own swap of the buy's stop for the raised one) are
recorded, not judged; a step whose sides differ fails the run. A step that fails is recorded
as failed, in the error's words; none after it is tried but the last, which puts the account back.

BESIDE THE DESK (R-RUNNER-201): the run is looped every thirty minutes, each run its own record.
It trades only a line the desk neither holds nor has an order working on; the desk's holdings
and its client's orders are not seen by this run's door (its Door's apart), so its day check and its
quiet read the account as this desk's own; it ends flat in its own lines, and a desk holding
found changed at its end is named a FIRST-LIGHT FAULT. It never begins within ten minutes of
a desk round, or in one (ROUNDS): the desk's round has the account. THE ROLL CALL (his 22 Dec):
two clean runs a market a day, from its turn of the rota (tape.turn: open, middle, close), no
more than three begun (tape.made).

NOTHING IS DONE, code 0: the market is not in continuous trading, a desk round is near, or no run
is owed.
NOTHING IS SENT, code not 0, unless the gateway is ready, both desks' kill switches off,
this one's drilled, and the account QUIET of this desk's own: nothing of its own held,
no order of its own open."""

from __future__ import annotations

import csv
import os
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path

from desk import (
    book,
    clearance,
    command,
    gateway,
    kill,
    listing,
    paper,
    placing,
    venues,
)
from desk import conformance_tape as tape
from desk.balanced import BALANCED_LINES
from desk.conformance_parts import (
    BOUGHT,
    NO_FILL,
    NO_FILL_UNTRIED,
    SKIPPED,
    Fresh,
    Old,
    Unpriced,
    booked,
    drawn,
    known,
)
from desk.conformance_parts import (
    FAILED as FAILED,
)
from desk.conformance_parts import (
    ROOM as ROOM,
)
from desk.conformance_parts import (
    TRIGGER as TRIGGER,
)
from desk.conformance_parts import (
    UNTRIED as UNTRIED,
)
from desk.conformance_parts import (
    Fall as Fall,
)
from desk.conformance_parts import (
    Plan as Plan,
)
from desk.conformance_parts import (
    Side as Side,
)
from desk.conformance_parts import (
    Unsettled as Unsettled,
)
from desk.conformance_parts import (
    _leave as _leave,
)
from desk.conformance_parts import (
    _send as _send,
)
from desk.conformance_parts import (
    live as live,
)
from desk.conformance_parts import (
    plan as plan,
)
from desk.conformance_parts import (
    pretend as pretend,
)
from desk.conformance_parts import (
    settle as settle,
)
from desk.conformance_tape import BARRED, MARKETS, NOT_MADE, NOTHING
from desk.ended import action, reasons
from desk.lines import REFERENCE, Line
from desk.listing import Listing
from desk.orders import Order
from desk.paper import Resting
from desk.running_notes import VENUES

LONGEST_RUN = 1800  #: seconds an order test may take: none begins with less left before the close

#: each market's run has its own client id at the gateway (both trade 14:30-16:30 UK; one id
#: refused the other, 326): London's, and the US's from a free row of the gateway's table
CLIENTS = {"london": 223, "us": 232}
CLIENT = CLIENTS["london"]  #: the read-only `why` and the London run
ROOT, HEAD = tape.RUNS_HOME, ("at", "step", "real", "pretend", "it said")
WHOLE = "the run"
UNSOLD = "still held"  #: how a finding of an earlier run's shares ends
SITS = " sat out: "  #: a leftover of this market's own line: it alone sits the run out, named
LEFT_OVER = "an earlier run's order settled"  #: its row: what it left at the broker, cancelled
ABOVE, WAITS = Decimal("1.05"), 30  #: a stop this far above the price paid; its seconds to sell
Wait = Callable[[float], None]  #: what lets a second pass
DONE = "CONFORMANCE {}: {} of {} steps done on {}, each recorded beside the pretend broker's in {}."
GIVEN = "the broker gave no reason"  #: an order it cancelled is never recorded with none
ROUNDS = tape.ROUNDS  #: a desk round's hours, where history.py reads them
#: Seen 16 November 2026 at the paper broker: a stop put above the market rests PreSubmitted
#: and does not sell; only a fall to its level fires one. The step records that, it does not fail.
RESTED = "it rested PreSubmitted"
STILL = "{}: put above the market " + RESTED + ", not sold in {} seconds"
SEEDED = " Its line drawn by seed {}."  #: a soak's round: the seed that drew its line
AMISS = " FAILED: {}. A later day tries again; {}." + tape.FAULT_MARKS[0] + "{}."
AS_FOUND, NOT_AS_FOUND = (
    "the account left as found",
    "the last step named, THE ACCOUNT IS NOT AS FOUND",
)


def _raised(side: placing.Paper, root: Path, listed: Listing, wait: Wait, door: paper.Door) -> Fall:
    """THE REAL STOP MADE TO SELL: the line's one stop is put above the price the buy just
    paid (ABOVE), by the adapter's own rule (Paper.settle), and the account read each second
    until the shares are gone; WAITS seconds unsold is an error. SOLD OR NOT, the line is then
    left under the buy's own stop for what is still held, or under none: no stop stays above
    the market for a sale to meet, and none rests with no share behind it."""

    def fall(order: Order) -> str | None:
        name = f"{order.order_id}-stop"

        def mine() -> Decimal:  #: its own fills only, read afresh
            return tape.own_shares(side.fills(), order.order_id, name)

        def held() -> tuple[Decimal, list[Resting], Decimal]:
            """The account's shares of the line, the run's own stop on it, and the run's own
            shares: a neighbour's buy or sale mid-run moves the first, never the last, and an
            earlier share's stop is never the run's to cancel."""
            shares, stops = placing.on(paper.read(door), listed, door)
            return shares, [o for o in stops if o.ref == name], min(shares, mine())

        paid = [fill.price for fill in book.fills(root) if fill.order_id == order.order_id]
        shares, stops, own = held()
        if not (paid and own):
            raise ValueError(f"{order.order_id}: no share of it is held for a stop to sell")
        above = listed.floor(max(paid) * ABOVE)
        try:
            with suppress(placing.Unprotected):  #: ended as it was sent: sold, if the shares go
                side.settle(listed, shares, stops, placing.Stop(own, above, name))
            for _ in range(WAITS):
                if not held()[2]:
                    return None
                wait(1)
            return STILL.format(name, WAITS)
        finally:
            shares, stops, own = held()
            back = placing.Stop(own, listed.floor(order.stop), name) if own else None
            side.settle(listed, shares, stops, back)

    return fall


def why(now: datetime) -> tuple[bool, str]:
    """THE READ: each cancelled order of the day and why, as client CLIENT, read-only; never
    in a desk round's hours."""
    door = paper.Door(CLIENT)
    if tape.round_at(now, 0):
        return False, "CONFORMANCE WHY: not read now, a desk round runs 08:00-08:30 and 14:30-15:00"
    said = [f"{ref}: {words or GIVEN}" for ref, words in reasons(door).items()]
    return True, "\n".join(said) or "CONFORMANCE WHY: no order was cancelled today"


def _barred(
    root: Path,
    market: str,
    now: datetime,
    door: paper.Door,
    book_died: Callable[[], tuple[str, ...]] = tuple,
) -> tuple[bool, str] | None:
    """Why no run is begun now, and whether that is all well; None when one may begin. A run held
    back by its switch or the day's unclean runs first books a died run's shares, no order sent."""
    venue, hours = MARKETS[market], venues.open_at(MARKETS[market], now)
    if hours is None or now >= hours.close:  #: the refusal sends nothing: no calendar gates it
        return True, NOTHING.format(market, f"{VENUES[venue]} is shut")
    if (hours.close - now).total_seconds() < LONGEST_RUN:
        return True, NOTHING.format(market, f"{VENUES[venue]} closes at {hours.close:%H:%M} UTC")
    if tape.round_at(now, tape.LEAD):
        return True, NOTHING.format(market, "a desk round runs 08:00-08:30 and 14:30-15:00")
    if now < (at := tape.turn(market, hours)):
        return True, NOTHING.format(market, f"the day's run waits for its turn, {at:%H:%M} UK")
    owed_none, clean = tape.made(root, market, now)
    if owed_none:  #: after a clean run no share is left to book: the broker is not asked
        return True, NOTHING.format(market, owed_none) + _said(() if clean else book_died())
    known, killed = (
        gateway.known(now, door=door),
        book.killed(root) or book.killed(root.parent / command.ROOT),
    )
    if not known or killed:
        return False, BARRED.format(market) + (killed or known.words) + (
            _said(book_died()) if killed else ""
        )
    return None


def _book_died(root: Path, clock: Callable[[], datetime], door: paper.Door) -> tuple[str, ...]:
    """The died runs' shares booked from the broker's word, nothing sent."""
    now = clock()
    told = placing.Paper(listing.read(known(), door), root, clock, door).fills()
    return booked(root, paper.whole(door), door, now.date(), told)


def _said(booked_words: Sequence[str]) -> str:
    """What a held-back run booked, for its one line."""
    return f" Booked: {'; '.join(booked_words)}." * bool(booked_words)


def _noted(
    root: Path,
    record: Path,
    run: Plan,
    beside: dict[str, str],
    clock: Callable[[], datetime],
    door: paper.Door,
    settled: Sequence[str] = (),
) -> tuple[list[tuple[str, ...]], list[str], Callable[[str, str], None]]:
    """The record's rows, the steps whose two sides did different things (the run's fault), and
    the note that writes a step's row: the pretend side priced at the real stop's fill."""
    rows, differ, none = list[tuple[str, ...]]([HEAD]), list[str](), set[str]()
    rows += [(clock().isoformat(), LEFT_OVER, words, "", "") for words in settled]
    book._write(record, rows)  #: before the first order: the desk sees the run going

    def note(step: str, real: str) -> None:
        try:
            cancelled = [
                f"{ref}: {words or GIVEN}" for ref, words in reasons(door).items() if ref in real
            ]
        except TimeoutError as slow:  # the reason is a note; a slow answer never ends the round
            cancelled = [f"reason not read: {slow}"]
        fills = book.fills(root)  #: the real side's: the pretend fills as many as each did
        bought = sum(f.quantity for f in fills if f.order_id == run.second.order_id)
        bought = bought if 0 < bought <= run.second.quantity else 0  #: outside it, left to differ
        stopped = [f for f in fills if f.order_id == f"{run.second.order_id}-stop"]
        if real.startswith(NO_FILL):  #: the real buy filled nothing: the pretend is given the same
            none.add(step)
            beside.update(pretend(run, unfilled=frozenset(none)))
        elif step == BOUGHT and bought:
            beside.update(pretend(run, bought=bought, unfilled=frozenset(none)))
        if step == TRIGGER and (stopped or RESTED in real):
            at, sold = (
                (stopped[-1].price, -sum(f.quantity for f in stopped)) if stopped else (None, 0)
            )
            sold = sold if 0 < sold <= bought else 0  #: outside it, left to differ
            beside.update(pretend(run, at, not stopped, bought, sold, frozenset(none)))
        rows.append((clock().isoformat(), step, real, beside.get(step, ""), "; ".join(cancelled)))
        book._write(record, rows)
        broken = any(
            row[2].startswith((FAILED, UNTRIED, SKIPPED)) for row in rows[1:]
        )  #: compared only
        same = action(real, "") == action(beside.get(step, ""), "")
        if not (broken or same or step == WHOLE):
            differ.append(step)

    return rows, differ, note


def replay(run: Plan, tape_file: Path) -> list[str]:
    """A KEPT TAPE AT THE PRETEND: the run played with what the real broker did (its part fill,
    its stop's fill or rest, its no-fills), and each step whose answer differs named by its step."""
    text = tape_file.read_text(encoding="utf-8")  # bounded: one run's dozen rows
    kept = list(csv.reader(text.splitlines()))[1:]
    real = {row[1]: row[2] for row in kept}
    none = frozenset(step for step, said in real.items() if said.startswith(NO_FILL))
    buy, stop = run.second.order_id, real.get(TRIGGER, "")
    bought = re.search(rf"{re.escape(buy)} \+(\d+) at", real.get(BOUGHT, ""))
    sold = re.search(rf"{re.escape(buy)}-stop -(\d+) at ([\d.]+)", stop)
    shares = int(bought[1]) if bought else 0
    beside = pretend(
        run,
        Decimal(sold[2]) if sold else None,
        not sold and RESTED in stop,
        shares,
        int(sold[1]) if sold else 0,
        none,
    )
    return [
        step
        for step, said in real.items()
        if step in beside and action(said, "") != action(beside[step], "")
    ]


HAD_WAITED = " It had waited on an old price: {}."  #: a due run barred after its wait: a fault
NO_LINE_FREE = "every plain line of the market is the desk's or has its order on it"


def _lived(side: Side, run: Plan, note: Callable[[str, str], None], record: Path) -> list[str]:
    """The run's steps, however they end: the account is put back, the end marked (tape_end)."""
    book.record_rates(side.root, run.today, run.rates)  #: the day's rates, before any order
    try:
        return live(side, run, note)
    except BaseException:  #: whatever stopped the run, the account is still put back
        _leave(side, run)
        raise
    finally:
        tape.tape_end(record).write_text(tape.ORDER_CODE)


def _moved(door: paper.Door, held: Mapping[str, Decimal]) -> str:
    """Said when a desk holding, as the run began, is not as it was: a FIRST-LIGHT FAULT."""
    now = {h.name: h.shares for h in paper.whole(door).holdings}
    moved = [f"{n} {was} -> {now.get(n, 0)}" for n, was in held.items() if now.get(n, 0) != was]
    return f" FIRST-LIGHT FAULT: the desk's holdings changed: {'; '.join(moved)}." * bool(moved)


def _plain(
    listed: Mapping[Line, Listing],
    fits: tuple[str, bool],
    busy: set[str],
    held: Mapping[str, Decimal],
    aside: Sequence[str] = (),
) -> list[Line]:
    """The venue's lines open to retail that the desk neither holds nor has an order on, and none
    sat out: no order of the run names a line whose leftover's sale went unfilled. The geared ones
    are offered beside the plain ones, never in their place: no plain line free, none at all. The
    plain holding's four lines are never the run's, held or not (RB-1041)."""
    free = [
        line
        for line in listed
        if (line.venue, line.retail) == fits
        if listed[line].contract not in busy and paper.own(line) not in held
        if line.symbol not in _sat(aside)
        if line.symbol not in {x.symbol for x in BALANCED_LINES}
    ]
    return free if any(line.leverage == 1 for line in free) else []


def _sat(aside: Sequence[str]) -> frozenset[str]:
    """The lines of this market sat out, each by its symbol."""
    return frozenset(a.split(SITS)[0] for a in aside if SITS in a)


def _told(
    counts: tuple[object, ...],
    seed: int | None,
    failed: list[str],
    rows: Sequence[Sequence[str]],
    run: Plan,
) -> str:
    """The run's one line: steps done, its soak's seed, what failed, the account's state and the
    first fault in its own words (the broker's, where it spoke)."""
    state = (
        NOT_AS_FOUND if rows[-2][2].startswith((FAILED, SKIPPED)) else AS_FOUND
    )  #: the last step's row
    said = DONE.format(*counts) + drawn(run, seed) + SEEDED.format(seed) * (seed is not None)
    first = next((row[2] for row in rows[1:] for f in failed[:1] if f.startswith(row[1])), "")
    return said + AMISS.format("; ".join(failed), state, first) * bool(failed)


def _part(rows: Sequence[Sequence[str]]) -> tuple[str, list[str]]:
    """What the run did not try: its line's words (empty when every step was tried) and the steps
    not tried, each by name; the unfilled buys are the broker's answer, named, never a failure."""
    unfilled = [row[1] for row in rows[1:] if row[2].startswith(NO_FILL)]
    untried = [row[1] for row in rows[1:] if row[2].startswith(NO_FILL_UNTRIED)]
    said = tape.PART.format("; ".join(unfilled) or "none", "; ".join(untried))
    return said * bool(untried), untried


def _closed(
    note: Callable[[str, str], None], rows: Sequence[Sequence[str]], failed: list[str]
) -> tuple[str, list[str]]:
    """The run's last row, whole, part or failed, and what _part says of it."""
    part, untried = _part(rows)
    note(WHOLE, f"{FAILED}at: {'; '.join(failed)}" if failed else part.strip() or "whole")
    return part, untried


def _own(root: Path) -> dict[str, int]:
    """What this run's own book holds, by the broker's name for each line."""
    held = book.positions(root)
    return {paper.own(x): held[x.symbol] for x in known() if x.symbol in held}


def _caught_up(
    root: Path, broker: placing.Paper, account: paper.Account, door: paper.Door, now: datetime
) -> tuple[str, ...]:
    """The run's own book brought to the broker's word: shares under its own stop that no book
    records are booked (`booked`), then a fill of the run's own orders on a line it
    holds, which a read that timed out never recorded, is entered, and each is said."""
    held = book.positions(root)  #: before `booked`: a line it stood in is never caught up again
    orphans = booked(root, account, door, now.date(), broker.fills())
    seen = {f.execution_id for f in book.fills(root)}
    new = [
        f
        for f in broker.fills()
        if f.symbol in held and f.execution_id not in seen and "conf" in f.order_id
    ]
    book._record(root, new)
    return orphans + tuple(
        f"{f.symbol} settled from the broker's fills: {f.order_id} {f.quantity:+}" for f in new
    )


def _left(root: Path) -> tuple[str, ...]:
    """What an earlier run's own book still holds, each said: the account is not quiet of it."""
    held = book.positions(root)
    return tuple(f"{s}: an earlier run's own {n} {UNSOLD}" for s, n in held.items())


def _other(market: str, found: Sequence[str]) -> tuple[list[str], list[str]]:
    """The findings that bar this market's run, and, on another market's lines, the orders of
    another client and an earlier run's shares (named, left), each by the line it opens with."""
    away = {n for x in known() if x.venue != MARKETS[market] for n in (x.symbol, paper.own(x))}
    here = {n for x in known() if x.venue == MARKETS[market] for n in (x.symbol, paper.own(x))}
    left = [
        f
        for f in found
        if f.endswith((clearance.NOT_OURS, UNSOLD)) and f.split(":")[0].split()[0] in away - here
    ]
    return [f for f in found if f not in left], left


def _barring(market: str, root: Path, clock: Callable[[], datetime], door: paper.Door) -> list[str]:
    """The day's check, run now: what it names that bars this market's run."""
    return _other(market, clearance.check(root, clock(), door).found or ())[0]


def _quiet(
    root: Path, market: str, seen: tuple[placing.Paper, paper.Account, datetime], door: paper.Door
) -> tuple[str, tuple[str, ...], list[str]]:
    """What the earlier runs left, settled, then the account's quiet judged on this market's own
    lines: the refusal in words (empty when quiet), what was settled, and what is named and left
    on the other market's lines."""
    broker, account, now = seen
    try:
        settled = _settled(root, broker, door, account, now, MARKETS[market])
    except Unsettled as unsettled:
        return f"{BARRED.format(market)}{unsettled}", (), []
    found, aside = _other(market, (*(clearance.check(root, now, door).found or ()), *_left(root)))
    out = [f for f in found if f.endswith(UNSOLD)]  #: its sale was sent: the line alone sits out
    found = [f for f in found if f not in out]
    aside += [f"{f.replace(': ', SITS, 1)}, its sale unfilled" for f in out]
    return BARRED.format(market) + _not_quiet(found, settled) if found else "", settled, aside


def _aside(aside: Sequence[str]) -> str:
    """What was named and left, for the run's line: this market's sat out, then the other's."""
    out, away = [a for a in aside if SITS in a], [a for a in aside if SITS not in a]
    said = f" {'; '.join(out)}." * bool(out)
    return said + f" Left, on the other market's lines: {'; '.join(away)}." * bool(away)


def _not_quiet(found: Sequence[str], settled: Sequence[str]) -> str:
    """Why the account is not quiet, and what was settled (cancelled) before the refusal."""
    said = f" (first settled: {'; '.join(settled)})" * bool(settled)
    return f"the paper account is not quiet: {'; '.join(found)}{said}"


def _settled(
    root: Path,
    broker: placing.Paper,
    door: paper.Door,
    account: paper.Account,
    now: datetime,
    venue: str,
) -> tuple[str, ...]:
    """What the earlier runs left at the broker, settled before anything is sent: the day's check
    comes first, so the settling sale is cleared by it (the check counts the run's own line so)."""
    clearance.check(root, now, door)
    return tuple(settle(root, broker, door, account, now, venue))


def _whole(
    root: Path, market: str, clock: Callable[[], datetime], door: paper.Door
) -> tuple[paper.Account, str]:
    """The account as the broker gives it, and what to say when it took over ten seconds (the run
    then sends nothing); a read that gets no end keeps every message the broker did send, with its
    time, beside the run's record, then ends as it did."""
    now = clock()
    try:
        account = paper.whole(door)
        took = (clock() - now).total_seconds()
        return account, f"the gateway took {took:.0f} seconds to answer" * (took > 10)
    except TimeoutError as silent:
        if heard := getattr(silent, "__notes__", []):
            kept = root / f"silence-{market}-{now:%Y%m%d-%H%M}.txt"
            kept.write_text("\n".join(heard) + "\n")
        raise


def trade(
    root: Path,
    market: str,
    clock: Callable[[], datetime],
    wait: Wait = time.sleep,
    seeded: bool = False,
) -> tuple[bool, str]:
    """THE COMMAND: whether all is well, and its one line (when, the module's words say). A soak's
    run is SEEDED: its line drawn by its moment in whole seconds, said, so it can be run again.
    AN OLD PRICE IS WAITED ON (RB-888): the run is then begun anew, its start rules and the account
    asked again; barred by them after that wait, it is a run not made, the old price named."""
    seed, fresh = (int(clock().timestamp()) if seeded else None), Fresh(clock, wait, root.parent)
    door = paper.Door(CLIENTS[market])  #: this market's own client; its apart set later
    died, earlier, waited = partial(_book_died, root, clock, door), list[str](), ""
    while True:
        if barred := _barred(root, market, clock(), door, died):
            if not waited:
                return barred
            settled = f" First settled: {'; '.join(earlier)}." * bool(earlier)
            return False, barred[1] + HAD_WAITED.format(waited) + settled + NOT_MADE
        try:
            return _begun(root, market, fresh, door, seed, earlier)
        except Old as old:
            waited = str(old)
            fresh.waited(old.line)


def _begun(
    root: Path, market: str, fresh: Fresh, door: paper.Door, seed: int | None, earlier: list[str]
) -> tuple[bool, str]:
    """A run no start rule bars, whole, and its one line. What it settles of earlier runs is added
    to `earlier`, so a run begun anew after a wait (Old, raised) still records it."""
    clock, wait, home = fresh.clock, fresh.wait, root.parent
    now, refused = clock(), next(x for x in REFERENCE if x.retail is False)
    today, fits = now.date(), (MARKETS[market], True)  #: the venue's own, open to retail
    kill.drill(root, now)  #: no order on a day the switch was not seen to work: raised if broken
    listings = listing.read(known(), door)
    account, slow = _whole(root, market, clock, door)
    if slow:
        return False, BARRED.format(market) + slow
    earlier += _caught_up(root, placing.Paper(listings, root, clock, door), account, door, now)
    held, busy, overlap = tape.share(account, _own(root))
    if overlap:
        return False, BARRED.format(market) + "; ".join(overlap)
    door = replace(door, apart=paper.Apart(frozenset(held)))  #: the desk's share is not this run's
    broker = placing.Paper(listings, root, clock, door)
    refusal, settled, aside = _quiet(root, market, (broker, account, now), door)
    earlier += settled
    if refusal:
        return False, refusal
    listed = {x.line: x for x in listings.values() if isinstance(x, Listing)}
    if not (plain := _plain(listed, fits, busy, held, aside)) and _plain(listed, fits, set(), {}):
        return False, NOTHING.format(market, NO_LINE_FREE) + NOT_MADE  #: not made is a failure
    try:  #: with no price of today nothing can be sized: the run was not made, so it fails
        rates = command.rates(home, today)
        run = plan(plain, refused, today, rates, f"{now:%H%M}", home, seed, fresh)
    except Old:  #: its line's price may still be waited on
        raise
    except Unpriced as unpriced:
        return False, NOTHING.format(market, unpriced) + NOT_MADE
    beside, fall = pretend(run), _raised(broker, root, listed[run.second.line], wait, door)
    check = partial(_barring, market, root, clock, door)
    side = Side(root, broker, check, fall, _sat(aside), door, fresh)
    record = root / f"{tape.SET_ASIDE}{market}-{now:%Y%m%d-%H%M}.csv"
    rows, differ, note = _noted(root, record, run, beside, clock, door, earlier)
    failed = _lived(side, run, note, record)
    failed += [f"{s} (THE TWO SIDES DID DIFFERENT THINGS)" for s in differ if s not in failed]
    part, untried = _closed(note, rows, failed)
    record = tape.keep(record, clean=not (failed or untried))
    done = len(beside) - len(failed) - len(untried)
    fault, counts = _moved(door, held), (market, done, len(beside), run.second.line.symbol, record)
    told = _told(counts, seed, failed, rows, run)
    return not (failed or fault), told + part + fault + _aside(aside)


def main(
    argv: Sequence[str],
    env: Mapping[str, str] = os.environ,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """THE COMMAND LINE: its one line of answer printed, and 0 when all is well."""
    root = Path(env["KESTREL2_DATA"]) / ROOT
    soaks = list(argv) in [["--conformance", m, "--soak"] for m in MARKETS]  #: one hourly round
    asks = soaks or list(argv) in [["--conformance", m] for m in MARKETS]
    if not (asks or list(argv) == ["--conformance-why"]) or not root.is_absolute():
        use = "python -m desk.conformance --conformance london|us|-why"
        raise SystemExit(f"{use}, KESTREL2_DATA whole")
    go = partial(tape.soak, trade=partial(trade, seeded=True)) if soaks else trade  #: soak records
    good, line = go(root, argv[1], clock) if asks else why(clock())
    print(line)  # noqa: T201 - the command's answer to whoever asked
    return int(not good)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
