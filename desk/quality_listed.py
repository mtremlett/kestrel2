"""The London lines whose price unit no kept broker listing gives, named before a red morning."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from desk import listing
from desk.lines import Line


def unlisted(root: Path, lines: tuple[Line, ...], day: date) -> list[str]:
    """One sentence a line, "SYMBOL: no listing kept ...", for each line of a currency with
    several units that no listing kept in either home (the data folder's, the trading desk's) on
    or before the day gives. Reads only what is kept; the broker is never asked."""
    known = listing.units(root, day, lines) | listing.units(root / "desk", day, lines)
    return [
        f"{line.symbol}: no listing kept on or before {day}, so its price unit is not known"
        for line in lines
        if line.symbol not in known
    ]
