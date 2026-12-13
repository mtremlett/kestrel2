"""quality_kinds - the kinds of finding the data quality monitor makes, in one closed list, and
what follows from each (asked of a source, quiet, the word it wakes by): no reader searches a
finding's sentence for what to do (failure pattern 8)."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import NamedTuple


class Kind(Enum):
    """The closed list of what a finding of the monitor can be; `TREAT` says what follows."""

    FRESH = "fresh"
    GAP = "gap"
    STALE = "stale"
    OUTAGE = "outage hole"
    HOLE = "other hole"
    FAULT = "fault"
    BROKER_DOWN = "broker down"
    BROKER_RESTART = "broker in its own restart"
    EMPTIED = "answered empty today"


class Treat(NamedTuple):
    """What follows from a kind: asked of a source, quiet (no alarm, exit 0), its word, and
    whether it is green (the job's and the record's exit 0 but for a quiet restart)."""

    asked: bool
    quiet: bool
    label: str
    green: bool = False


TREAT = {
    Kind.FRESH: Treat(False, False, "none", True),
    Kind.GAP: Treat(True, False, "gap"),
    Kind.STALE: Treat(True, False, "stale"),
    Kind.OUTAGE: Treat(True, False, "hole"),
    Kind.HOLE: Treat(False, False, "hole"),
    Kind.FAULT: Treat(False, False, "source"),
    Kind.BROKER_DOWN: Treat(False, False, "unknown"),
    Kind.BROKER_RESTART: Treat(False, True, "unknown"),
    Kind.EMPTIED: Treat(False, False, "unknown"),
}


class Finding(str):
    """A finding's words, its kind and its day beside them; equal to its words, read by those."""

    kind: Kind
    first: date | None  #: the day to ask from: the first day at fault, or the last day held

    def __new__(cls, words: str, kind: Kind, first: date | None = None) -> Finding:
        """The words, holding the kind and the day."""
        held = super().__new__(cls, words)
        held.kind, held.first = kind, first
        return held


def kind(why: Finding) -> str:
    """The kind of a red cell for the greenkeeper (`quality.kind`): its word from the table."""
    return TREAT[why.kind].label
