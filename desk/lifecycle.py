"""The leveraged-product lifecycle watch (BIC-11): an issuer's closure, a compulsory redemption or
an ISA eligibility change on a line the desk holds or researches is an alert, one per notice."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import Enum

from desk.lines import Line


class Kind(Enum):
    """What an issuer or an ISA manager announced."""

    CLOSURE = "issuer closure"
    REDEMPTION = "compulsory redemption"
    ISA_CHANGE = "ISA eligibility change"


@dataclass(frozen=True)
class Notice:
    """One published notice about a line: what, when it bites and who said so."""

    symbol: str
    kind: Kind
    day: date  #: the day it takes effect
    source: str  #: where it was published: the issuer's notice, the exchange's


def alerts(
    notices: Iterable[Notice], held: Iterable[Line], researched: Iterable[Line]
) -> tuple[str, ...]:
    """One alert line per notice on a held or researched line, held ones first named as held;
    a notice on any other symbol raises nothing."""
    held_symbols = {line.symbol for line in held}
    known = held_symbols | {line.symbol for line in researched}
    return tuple(
        f"LIFECYCLE {n.symbol} ({'held' if n.symbol in held_symbols else 'researched'}):"
        f" {n.kind.value} on {n.day.isoformat()}, per {n.source}"
        for n in notices
        if n.symbol in known
    )
