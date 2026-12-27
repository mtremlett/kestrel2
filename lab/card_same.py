"""card_same - THE FROZEN ROWS' HOLDINGS KEPT AND COMPARED, BEFORE AND AFTER A CHANGE.

`kept` takes each row's holdings, a day by line, and keeps one digest per session before the
sealed last year, named with the digest of the bars they were made on. `compare` says for each
row the same, moved from its first differing session (a new try), or in one record alone. Two
records made on different bars are refused. No return, rung or verdict is worked out."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date

import numpy as np
from numpy.typing import NDArray

Holdings = dict[str, tuple[tuple[date, ...], NDArray[np.int64]]]


@dataclass(frozen=True)
class Kept:
    """The bars' name and, per row, each kept session with the digest of its holdings."""

    bars: str
    rows: dict[str, tuple[tuple[date, str], ...]]

    def text(self) -> str:
        """The record as plain text, one line per row session."""
        lines = [f"bars {self.bars}"]
        lines += [
            f"{n} {d.isoformat()} {h}" for n, row in sorted(self.rows.items()) for d, h in row
        ]
        return "\n".join(lines) + "\n"

    @classmethod
    def parse(cls, text: str) -> Kept:
        """Read a record back from its text."""
        head, *body = text.splitlines()
        rows: dict[str, list[tuple[date, str]]] = {}
        for line in body:
            name, day, digest = line.split(" ")
            rows.setdefault(name, []).append((date.fromisoformat(day), digest))
        return cls(head.removeprefix("bars "), {n: tuple(r) for n, r in rows.items()})


def kept(holdings: Holdings, bars: str, sealed: date) -> Kept:
    """Keep a digest of each session of each row, never the sealed day or after."""
    rows = {}
    for name, (days, decided) in holdings.items():
        if len(days) != len(decided):
            raise ValueError(f"row {name}: {len(days)} days but {len(decided)} lines of holdings")
        rows[name] = tuple(
            (d, hashlib.sha256(np.ascontiguousarray(decided[i]).tobytes()).hexdigest()[:16])
            for i, d in enumerate(days)
            if d < sealed
        )
    return Kept(bars, rows)


def compare(before: Kept, after: Kept) -> dict[str, str]:
    """Say for each row whether any holding moved, and from which session."""
    if before.bars != after.bars:
        raise ValueError(f"bars differ: {before.bars} against {after.bars}: not compared")
    said = {}
    for name in sorted(before.rows.keys() | after.rows.keys()):
        if name not in before.rows or name not in after.rows:
            said[name] = "in one record alone"
            continue
        a, b = before.rows[name], after.rows[name]
        first = next((x[0] for x, y in zip(a, b, strict=False) if x != y), None)
        if first is None and len(a) != len(b):
            first = (a if len(a) > len(b) else b)[min(len(a), len(b))][0]
        said[name] = "the same" if first is None else f"moved from {first}, a new try"
    return said
