"""night_series - THE NIGHT'S REFERENCE SERIES. Each night the archive is asked for every
reference series and for bitcoin's dollar price, the one line that trades every day of the week
and is never traded. Each answer is kept whole under its own name; a refusal is named and stops
nothing else. The asking is lab/universe.py's, the one door for reading prices."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from desk import archive, bars, store
from desk.lines import EVERY_DAY_SERIES, Line


def wanted(reference: Sequence[Line]) -> tuple[Line, ...]:
    """The night's series: each reference series, then bitcoin's dollar price."""
    return (*reference, *EVERY_DAY_SERIES)


def keep(root: Path, answers: Mapping[Line, store.Answer]) -> str:
    """Keep each answered series' daily bars at root through the one checked writer under its own
    name. A series the archive refused is named; the rest are kept."""
    refused: list[str] = []
    for line, answer in answers.items():
        if isinstance(answer, store.Refused):
            refused.append(f"{line.symbol} ({answer.reason})")
        else:
            archive.keep_reference(root / bars.LIVE, line, answer)
    return f"; reference series refused: {', '.join(refused)}" if refused else ""
