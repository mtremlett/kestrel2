"""longrun_kinds - THE OTHER KINDS' MONTH-END HISTORY: each kind is kept from a named free source
(no account) or listed as missing, nothing standing in for it. Shares outside the United States:
French's Developed ex US table, the same columns as his US one, from July 1990. Bonds, gold,
commodities and property publish only monthly averages or need an account."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from desk.bars import Source
from desk.lines import Line
from lab.longrun import indexes
from lab.universe_history import fill

EX_US = "shares outside the United States"
FREE_KINDS = {
    EX_US: (
        Line(
            "EXUS",
            "US",
            "USD",
            1,
            underlying="shares outside the US, total return",
            source="French",
        ),
        date(1990, 7, 1),
    ),
}
MISSING = (
    "long government bonds",
    "medium government bonds",
    "gold",
    "commodities",
    "property",
)


def keep(path: Path, kind: str, text: str) -> int:
    """The kind's months kept through the one writer, each once; how many were new. A kind with
    no source is refused by name."""
    if kind not in FREE_KINDS:
        raise ValueError(f"{kind!r} has no free month-end source: {', '.join(MISSING)} are missing")
    line, start = FREE_KINDS[kind]
    return fill(path, line, Source.FRENCH, indexes(text, start)[0])
