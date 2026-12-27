"""share_universe - THE SINGLE-SHARE LIST AS IT STOOD ON A PAST DAY: of a published list's
members, the companies that traded that day, and those with no price that day, named apart."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import NamedTuple


class Universe(NamedTuple):
    """The members held on a day, in name order, and the members with no price that day."""

    held: tuple[str, ...]
    missing: tuple[str, ...]


def on_day(members: Iterable[str], traded: Mapping[str, Iterable[date]], day: date) -> Universe:
    """Split the members by whether each has a price on exactly that day; no later day is read."""
    names = sorted(set(members))
    held = tuple(n for n in names if day in set(traded.get(n, ())))
    return Universe(held, tuple(n for n in names if n not in held))
