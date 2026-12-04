"""conformance_tape - what the conformance run needs to know of the desk beside it: a desk
round's hours (no run begins within LEAD minutes of one), the desk's own share of the account read
before a run, whether a holding of the desk's moved while the run was made, and the soak: one
conformance round, its line kept in the soak ledger (`soak.csv`, R-RUNNER-223), whatever ended it.
THE GOAL AS A NUMBER (his Thu 3 Dec, "a consistent run of green trades"): each market's runs done
clean in a row, read from that ledger by one function (streaks), told in his hourly (told)."""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from datetime import time as hour
from decimal import Decimal
from itertools import islice
from pathlib import Path

from desk import paper, reports, venues

RUNS_HOME = "conformance"  #: its records' folder, beside the desk's (command.ROOT)
MARKETS = {"london": "LSE", "us": "US"}  #: the command's word for each venue
MARKET_NAMES = {"london": "UK", "us": "US"}  #: each market, as his message names it
NOTHING, BARRED = "CONFORMANCE {}: nothing done, {}.", "CONFORMANCE {} NOT BEGUN, nothing sent: "
RUN_STOPPED = "CONFORMANCE {} FAULT, the run stopped: "  #: a run ended by an error: its ledger row
FAULT_MARKS = (" Its fault: ", "nothing sent: ", "FIRST-LIGHT FAULT: ", "the run stopped: ")
EVERY = timedelta(minutes=15)  #: the runner's round of each soak (its daily.py: every=900)
LEAD = 5  #: minutes before a desk round's start from which no run begins
#: A desk round's hours (UK), when the read of the day's cancelled orders is not made.
ROUNDS = ((hour(8, 0), hour(8, 30)), (hour(14, 30), hour(15, 0)))
#: When each venue's round of orders may begin (UK): no London market order sent before 09:00 has
#: filled, 31 of 31 after it did (R-RUNNER-453), so London's waits out the dead window.
STARTS = {"LSE": hour(9, 0), "US": hour(14, 30)}


def round_at(now: datetime, lead: int) -> bool:
    """Whether a desk round runs at the moment, or begins within lead minutes."""
    at = venues.uk_time(now).time()
    ahead = (datetime.combine(date.min, at) + timedelta(minutes=lead)).time()
    return any(start <= ahead < end or start <= at < end for start, end in ROUNDS)


NEIGHBOURS = frozenset(
    {str(paper.DESK), str(paper.ZOO_CLIENT)}
)  #: the clients the run trades beside


@dataclass(frozen=True)
class Share(paper.Apart):
    """THE RUN'S SHARE of an account it trades beside the desk and the zoo (a Door's apart): the
    shares the desk's and the zoo's stops rest for are theirs, taken off each holding at every
    read, and their orders are not seen. What is left of a line is the run's own, whoever sells
    or buys on the other side meanwhile. Nothing is kept: it is read from the account each time."""

    def without(self, account: paper.Account) -> paper.Account:
        """The account less the desk's and the zoo's side of it."""
        held = [
            replace(
                h, shares=h.shares - reports.covered(account.orders, h.name.split()[0], NEIGHBOURS)
            )
            for h in account.holdings
        ]
        orders = tuple(o for o in account.orders if o.client not in NEIGHBOURS)
        return paper.Account(tuple(h for h in held if h.shares), orders)


def share(
    raw: paper.Account, mine: Mapping[str, int]
) -> tuple[dict[str, Decimal], set[str], tuple[str, ...]]:
    """The desk's share of the account, read whole before the run: what it holds, by the
    broker's name for each (what the broker holds less the run's own book, mine, by the
    broker's name: an earlier run's leftover on a held line is its own, never the desk's), and
    the lines (contracts) the desk's or the zoo's clients have an order working on that is no
    stop to sell. A line the broker holds fewer shares of than the run's own book is named."""
    held = {h.name: h.shares - mine.get(h.name, 0) for h in raw.holdings}
    overlap = tuple(
        f"{n}: the broker holds {raw_held}, fewer than this run's own book {mine[n]}"
        for n, raw_held in ((h.name, h.shares) for h in raw.holdings)
        if n in mine and raw_held < mine[n]
    )
    busy = {
        o.contract for o in raw.orders if o.client in NEIGHBOURS and not reports.stop_to_sell(o)
    }
    return {n: s for n, s in held.items() if s}, busy, overlap


def moved(held: Mapping[str, Decimal]) -> str:
    """Said when a desk holding, as the run began, is not as it was: a FIRST-LIGHT FAULT."""
    now = {h.name: h.shares for h in paper.whole().holdings}
    moved = [
        f"{name} {was} -> {now.get(name, 0)}"
        for name, was in held.items()
        if now.get(name, 0) != was
    ]
    return f" FIRST-LIGHT FAULT: the desk's holdings changed: {'; '.join(moved)}." * bool(moved)


Round = Callable[[Path, str, Callable[[], datetime]], tuple[bool, str]]  #: conformance.trade
LEDGER, HEAD = "soak.csv", ("at", "market", "answer")


def soak(root: Path, market: str, clock: Callable[[], datetime], trade: Round) -> tuple[bool, str]:
    """One round, and its line in the ledger: whether all is well, and the round's one line."""
    now = clock()
    try:
        good, line = trade(root, market, clock)
    except Exception as error:  #: never silence: the row says it, and the error stands
        _kept(root, now, market, f"{RUN_STOPPED.format(market)}{type(error).__name__}: {error}")
        raise
    _kept(root, now, market, line)
    return good, line


def _kept(root: Path, now: datetime, market: str, line: str) -> None:
    """A round's line, added to the soak ledger."""
    path = root / LEDGER
    fresh = not path.exists()
    root.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as kept:
        out = csv.writer(kept)
        if fresh:
            out.writerow(HEAD)
        out.writerow((now.isoformat(), market, line))


@dataclass(frozen=True)
class Streak:
    """A market's runs as the ledger has them, newest back."""

    clean: int  #: runs done with no fault, in a row: the goal's number
    begun: datetime | None  #: the newest run begun (its steps tried), clean or not
    fault: tuple[datetime, str] | None  #: the newest fault: when, its line and its own words


def _fault(said: str) -> str:
    """A fault's own words: what follows its last marker (FAULT_MARKS), else the whole line."""
    cut = max(FAULT_MARKS, key=said.rfind)
    return said[said.rfind(cut) + len(cut) :].removesuffix(".") if cut in said else said


def streaks(root: Path) -> dict[str, Streak]:
    """THE ONE FUNCTION: each market's clean runs in a row, its newest run begun and its newest
    fault, from the soak ledger. A round that did nothing (NOTHING) is neither; every other row
    that is not a run done clean is a fault, and the count starts again."""
    path, kept = root / LEDGER, {m: Streak(0, None, None) for m in MARKETS}
    if not path.exists():
        return kept
    with path.open(newline="", encoding="utf-8") as ledger:  #: a line at a time, as it grows
        for at, market, said in islice(csv.reader(ledger), 1, None):
            kept[market] = _after(kept[market], market, datetime.fromisoformat(at), said)
    return kept


def _after(was: Streak, market: str, when: datetime, said: str) -> Streak:
    """A market's streak after one more round of the ledger."""
    if said.startswith(NOTHING.format(market, "")[:-3]):
        return was
    done = " steps done on " in said
    if done and not any(word in said for word in ("FAILED", "FAULT")):
        return Streak(was.clean + 1, when, was.fault)
    on = re.search(r" steps done on (\S+?),", said)  #: the line it traded, if it began
    who = on[1] if on else MARKET_NAMES[market]
    return Streak(0, when if done else was.begun, (when, f"{who}: {_fault(said)}"))


def _stalled(market: str, begun: datetime | None, now: datetime) -> timedelta | None:
    """How long the market has been open with no run begun, from its runs' start, a desk round's
    end or its last run, when that is two rounds (EVERY) or more; else None."""
    hours = venues.open_at(MARKETS[market], now)
    if hours is None or now >= hours.close or round_at(now, LEAD):
        return None
    uk = venues.uk_time(now)
    starts = [datetime.combine(uk.date(), STARTS[MARKETS[market]], uk.tzinfo), hours.open]
    ends = [datetime.combine(uk.date(), end, uk.tzinfo) for _, end in ROUNDS]
    since = max(*starts, *(end for end in ends if end <= now), begun or hours.open)
    return now - since if now - since >= 2 * EVERY else None


def told(root: Path, now: datetime) -> str:
    """His hourly line: each market's clean runs in a row and the last fault, in its own words;
    and a market open with no run begun for two rounds, said as a FAULT, never silence."""
    kept = streaks(root)
    said = "\nConformance: " + ", ".join(f"{MARKET_NAMES[m]} {s.clean}" for m, s in kept.items())
    said += " clean in a row"
    faults = [s.fault for s in kept.values() if s.fault]
    if faults:
        at, words = max(faults)
        said += f"; last fault {venues.uk_time(at):%H:%M} UK, {words}"
    for market, s in kept.items():
        if late := _stalled(market, s.begun, now):
            minutes = int(late.total_seconds() // 60)
            said += (
                f"\n🚨 Conformance FAULT: no {MARKET_NAMES[market]} run begun for {minutes} minutes"
            )
            said += " while its market is open"
    return said
