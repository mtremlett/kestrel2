"""grid_queue - THE LADDER'S WAITING LIST OF THE SEARCH'S FINDS (RB-828).

A find, and only a find, joins the list with its rule, line, bar size, stop, setting and the count
of tries it was picked from. The same find sent twice joins once; a find with no tries counted is
refused, since its luck could not be judged. The list is written as text and read back whole.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal

from lab.grid_finds import Found, Kind
from lab.plateau import Setting, Value


@dataclass(frozen=True)
class Candidate:
    """One find waiting for the ladder, with the tries it was picked from."""

    rule: str
    line: str
    timeframe: str
    stop: str
    setting: Setting
    tries: int


def joined(
    waiting: tuple[Candidate, ...],
    found: Found,
    *,
    rule: str,
    line: str,
    timeframe: str,
    stop: str,
    tries: int,
) -> tuple[Candidate, ...]:
    """The list with this find added once; a lead or a refusal leaves it as it was."""
    if tries < 1:
        raise ValueError(f"{rule} {line}: tries {tries} - a find's luck cannot be judged")
    if found.kind is not Kind.FIND or found.setting is None:
        return waiting
    entry = Candidate(rule, line, timeframe, stop, found.setting, tries)
    return waiting if entry in waiting else (*waiting, entry)


def text(waiting: tuple[Candidate, ...]) -> str:
    """The list written out."""
    rows = [
        [
            c.rule,
            c.line,
            c.timeframe,
            c.stop,
            [v if isinstance(v, int) else str(v) for v in c.setting],
            c.tries,
        ]
        for c in waiting
    ]
    return json.dumps(rows)


def read(written: str) -> tuple[Candidate, ...]:
    """The list read back from its text."""
    return tuple(
        Candidate(r, ln, tf, st, _value_back(s), n) for r, ln, tf, st, s, n in json.loads(written)
    )


def _value_back(values: list[Value | str]) -> Setting:
    """A written setting's values: whole numbers stay whole, a quoted one is a decimal."""
    return tuple(Decimal(v) if isinstance(v, str) else v for v in values)
