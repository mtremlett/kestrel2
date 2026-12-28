"""streak - FIRST-LIGHT COUNTED BY THE DESK ITSELF (NS-10): ten consecutive days that each
count, from the day records alone. A day counts only by day.Record's verdict (its book was the
broker's, no halt in force, its orders sent and none stopped), so a day that sent nothing is
never green; the records hold every session in order (day._kept), so adjacent records are
adjacent sessions and one day that does not count ends the run."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from desk.day import Record

NEEDED = 10  #: the days in a row that make FIRST-LIGHT
SIXTY = 60  #: the sessions after FIRST-LIGHT the A-GATE asks
SIXTY_COUNTED = 57  #: of the latest sixty, at least this many counted
SIXTY_LAST = 20  #: and each of the last this many


@dataclass(frozen=True)
class Streak:
    """The run of counting days that ends the records, and the last day that broke one."""

    days: int
    broke: date | None  #: the latest day that did not count; None, none has not
    after: int = 0  #: sessions after the first ten in a row, the latest sixty at most
    after_counted: int = 0  #: how many of those counted
    sixty_met: bool = False  #: the A-GATE criterion: sixty after, 57 counted, last 20, book known

    @property
    def reached(self) -> bool:
        """FIRST-LIGHT: the run is ten days or more."""
        return self.days >= NEEDED

    def says(self) -> str:
        """The run in plain English, for the operator."""
        since = f", since {self.broke} did not count" * (self.broke is not None)
        run = f"{self.days} of {NEEDED} clean days in a row{since}."
        if self.after:
            sixty = f"{self.after} of {SIXTY} sessions after it, {self.after_counted} counted"
            return f"FIRST-LIGHT met; {sixty}; now {run}"
        if self.reached:
            return f"FIRST-LIGHT: {self.days} clean days in a row."
        return run


def _after_first_light(records: Sequence[Record]) -> Sequence[Record]:
    """The latest sixty sessions after the first ten in a row; empty before those ten."""
    run = 0
    for n, record in enumerate(records):
        run = run + 1 if record.counts else 0
        if run == NEEDED:
            return records[n + 1 :][-SIXTY:]
    return ()


def count(records: Sequence[Record]) -> Streak:
    """The streak the records, oldest first, end with."""
    after = _after_first_light(records)
    good = [r.counts for r in after]
    known = all(r.profit is not None and not r.mismatches for r in after)
    met = len(after) == SIXTY and sum(good) >= SIXTY_COUNTED and all(good[-SIXTY_LAST:]) and known
    days = 0
    for record in reversed(records):
        if not record.counts:
            return Streak(days, record.day, len(after), sum(good), met)
        days += 1
    return Streak(days, None, len(after), sum(good), met)
