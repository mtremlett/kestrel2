"""conformance_tape - what the conformance run needs to know of the desk beside it: a desk
round's hours (no run begins within LEAD minutes of one), the desk's own share of the account read
before a run, whether a holding of the desk's moved while the run was made, and the soak: one
conformance round, its line kept in the soak ledger (`soak.csv`, R-RUNNER-223)."""

from __future__ import annotations

import csv
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from datetime import time as hour
from decimal import Decimal
from pathlib import Path

from desk import paper, reports, venues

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


@dataclass(frozen=True)
class Beside(paper.Apart):
    """THE DESK'S SHARE as shares, by the broker's name for each line: the run reads the account
    less that many shares of a line (never the whole line) and less the orders of the desk's
    clients (the desk's 222, the zoo's 224). `holdings` stays empty, so no symbol is the desk's
    to `reports.ours`: the run's own fill or order on a line the desk holds is its own."""

    shares: Mapping[str, Decimal] = field(default_factory=dict)

    def without(self, account: paper.Account) -> paper.Account:
        """The account less the desk's share: what is left is the run's own to judge."""
        left = (replace(h, shares=h.shares - self.shares.get(h.name, 0)) for h in account.holdings)
        side = {str(paper.DESK), str(paper.ZOO_CLIENT)}
        orders = tuple(o for o in account.orders if o.client not in side)
        return paper.Account(tuple(h for h in left if h.shares), orders)


def share(
    raw: paper.Account, mine: Mapping[str, int]
) -> tuple[dict[str, Decimal], set[str], tuple[str, ...]]:
    """The desk's share of the account, read whole before the run: its shares of each line, by
    the broker's name, and the lines (contracts) its clients have an order working on, but for a
    stop that protects a share it holds. mine is the run's own book by the broker's name: what
    the broker holds above it is the desk's; a line it holds fewer shares of than that is named."""
    gap = {h.name: h.shares - mine.get(h.name, 0) for h in raw.holdings}
    held = {name: more for name, more in gap.items() if more > 0}
    overlap = tuple(
        f"{h.name}: the broker holds {h.shares}, this run's own book {mine[h.name]}; the desk's "
        "share and the run's own meet on one line"
        for h in raw.holdings
        if h.name in mine and gap[h.name] < 0
    )
    side = {str(paper.DESK), str(paper.ZOO_CLIENT)}
    kept = {h.symbol for h in raw.holdings if h.name in held}  #: a stop on these protects a share
    busy = {
        o.contract
        for o in raw.orders
        if o.client in side and not (reports.stop_to_sell(o) and o.symbol in kept)
    }
    return held, busy, overlap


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
    good, line = trade(root, market, clock)
    path = root / LEDGER
    fresh = not path.exists()
    root.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as kept:
        out = csv.writer(kept)
        if fresh:
            out.writerow(HEAD)
        out.writerow((now.isoformat(), market, line))
    return good, line
