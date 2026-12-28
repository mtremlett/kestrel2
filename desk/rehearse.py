"""rehearse - A STRETCH OF A PLANTED DAY LIVED THROUGH THE DESK'S OWN STEP (root blocker 560).
Given a desk on a scratch folder and a start and an end moment in UTC, the desk's own step
(running.step) is called at every five minutes from the start, up to but not including the
end, on that fixed clock alone: no real clock is read, nothing is placed beyond what the step
does, and nothing of the step is imitated. A step that fails is kept with its moment and its
error's kind and words, and the next step is lived all the same; one that failed while a market
was open is a lost round. What the stretch did is then
read from what the desk itself wrote: the orders its book says may have reached the broker in
the stretch, and whether that day's record counts by the desk's own verdict (no record: it
does not count), and why it does not, in the words the desk sends him that evening."""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import datetime

from desk import book, day_told, halt, running, venues
from desk.book_fills import positions
from desk.command import EVERY  #: how often the runner asks the desk for a step
from desk.day_parts import records
from desk.running_notes import VENUES, Desk


@dataclass(frozen=True)
class Lived:
    """What a rehearsed stretch did, as the desk itself wrote it."""

    steps: int  #: the steps lived, failed ones among them
    faults: tuple[tuple[datetime, str], ...]  #: each failed step's moment and "Kind: words"
    sent: tuple[str, ...]  #: the order ids the book says may have reached the broker, in order
    counted: bool  #: the start's day has a record and it counts; no record does not count
    told: tuple[str, ...]  #: every message the desk sent him in the stretch, in order
    booked: dict[str, int]  #: the shares its book holds by line once the stretch is over
    stopped: tuple[str, ...]  #: the reason of each halt the desk's record holds in force at the end
    uncounted: str  #: why the start's day did not count, or that it has no record; "" if it counts

    @property
    def lost(self) -> tuple[datetime, ...]:
        """The rounds lost, in order: each failed step's moment with London or New York open."""
        return tuple(at for at, _ in self.faults if any(venues.open_at(v, at) for v in VENUES))


def lived(desk: Desk, start: datetime, end: datetime) -> Lived:
    """Live the desk's own step at every five minutes from start, up to but not including end."""
    if end <= start:
        raise ValueError(f"a rehearsal from {start} to {end} lives no step: its end must be later")
    faults: list[tuple[datetime, str]] = []
    told: list[str] = []

    def post(text: str) -> int:
        told.append(text)
        return real.post(text)

    real, desk = desk, replace(desk, post=post)
    before, steps, now = book.reached(desk.root), 0, start
    while now < end:
        try:
            running.step(desk, now)
        except Exception as failed:
            logging.exception("the rehearsed step at %s failed; the next is lived", now)
            faults.append((now, f"{type(failed).__name__}: {failed}"))
        steps, now = steps + 1, now + EVERY
    went = [x.order_id for x in book.chains(desk.root) if x.order_id not in before]
    sent = tuple(name for name in went if name in book.reached(desk.root))
    kept = [r for r in records(desk.root) if r.day == start.date()]
    stopped = tuple(h.why for h in halt.in_force(desk.root))
    counts = bool(kept) and kept[-1].counts
    why = day_told.lost(desk.root, kept[-1]) if kept else f"{start:%a %d %b} has no record"
    held = positions(desk.root)
    return Lived(steps, tuple(faults), sent, counts, tuple(told), held, stopped, why)
