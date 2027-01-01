"""card_same - THE FROZEN ROWS' HOLDINGS KEPT AND COMPARED, BEFORE AND AFTER A CHANGE.

`kept` takes each row's holdings, a day by line, and keeps one digest per session before the
sealed last year, each digest naming the row's funds with their weights, and the record is named
with the digest of the bars they were made on. `compare` says for each row the same, moved from
its first differing session (a new try), or in one record alone. Two records made on different bars
are refused. No return, rung or verdict is worked out.
`python -m lab.card_same keep FILE` writes the record of the frozen batch, read through the
judge's door on the sealed prices; `compare BEFORE AFTER` says each row the same, moved or alone."""

from __future__ import annotations

import hashlib
import os
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from desk import bars as store
from desk.lines import Line
from desk.store import Bar
from lab import card_board, card_freeze, card_rows, history_bars, judge_london

Holdings = dict[str, tuple[tuple[date, ...], tuple[str, ...], NDArray[np.int64]]]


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
    for name, (days, funds, decided) in holdings.items():
        if len(days) != len(decided):
            raise ValueError(f"row {name}: {len(days)} days but {len(decided)} lines of holdings")
        if len(funds) != decided.shape[1]:
            raise ValueError(
                f"row {name}: {len(funds)} fund names for {decided.shape[1]} columns of holdings"
            )
        rows[name] = tuple(
            (d, _digest(funds, decided[i])) for i, d in enumerate(days) if d < sealed
        )
    return Kept(bars, rows)


def _digest(funds: tuple[str, ...], weights: NDArray[np.int64]) -> str:
    """One session's digest: the columns' funds and their weights, so a switch of fund is a move."""
    named = "\0".join(funds).encode() + b"\0"
    return hashlib.sha256(named + np.ascontiguousarray(weights).tobytes()).hexdigest()[:16]


def _funds(name: str) -> tuple[str, ...]:
    """The funds a row's holdings are the columns of, in the board's own order: the market first,
    the row's other funds, cash last, as `card_board.read` lays them out. Copied, not shared:
    `card_board.py` is in every row's frozen mark, so an edit there would stop them all."""
    row = card_rows.one(name, card_rows.CARDS)
    others = (f for f in row.lines if f not in (card_board.MARKET, card_board.CASH))
    return (card_board.MARKET, *others, card_board.CASH)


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


@dataclass
class _Served:
    """A price door that keeps every bar it serves, and its traded prices too, for one digest."""

    door: card_board.Door
    sent: list[str]

    def __post_init__(self) -> None:
        if traded := getattr(self.door, "traded", None):  #: only a door that serves them
            self.traded: card_board.Door = _Served(traded, self.sent)

    def __call__(self, line: Line) -> Sequence[Bar]:
        bars = self.door(line)
        self.sent.append(f"{line!r} {bars!r}")
        return bars


def _keep(out: Path, door: card_board.Door) -> int:
    """Each frozen row's holdings before the seal, named by the bars served; a row that waits for
    data is named with its reason and left out."""
    frozen = tomllib.loads(
        card_freeze.FROZEN_ROWS.read_text(encoding="utf-8")  # bounded: the batch, a few dozen rows
    )["rows"]
    sent: list[str] = []
    served = judge_london.Door(_Served(door, sent))
    holdings: Holdings = {}
    for name in sorted(frozen):
        try:
            fed = card_board.read(name, served)
        except card_board.Waits as lacks:
            sys.stdout.write(f"{name}: {lacks}\n")
            continue
        whole = fed if fed.whole is None else fed.whole
        holdings[name] = (whole.days, _funds(name), whole.decided)
    if not holdings:
        sys.stdout.write("could not tell: no row was read, so no record is written\n")
        return 1
    #: each answer once: a change that asks for a line more often has not changed the bars
    digest = hashlib.sha256("\n".join(sorted(set(sent))).encode()).hexdigest()[:16]
    try:
        record = kept(holdings, bars=digest, sealed=history_bars.SEALED_TO + timedelta(1))
    except ValueError as refused:  #: a row's days, holdings and fund names do not fit
        sys.stdout.write(f"{refused}; no record is written\n")
        return 1
    out.write_text(record.text(), encoding="utf-8")
    sys.stdout.write(f"{out}: {len(holdings)} rows kept, bars {digest}\n")
    return 0


def _compare(before: Path, after: Path) -> int:
    """Each row's word, or the refusal when the two records were made on different bars."""
    first = Kept.parse(before.read_text(encoding="utf-8"))  # bounded: one record, fixed by the seal
    second = Kept.parse(after.read_text(encoding="utf-8"))  # bounded: one record, fixed by the seal
    try:
        said = compare(first, second)
    except ValueError as refused:  #: the only refusal `compare` makes: different bars
        sys.stdout.write(f"{refused}\n")
        return 1
    sys.stdout.writelines(f"{name}: {word}\n" for name, word in said.items())
    return 0


def main(
    argv: Sequence[str], door: card_board.Door | None = None, env: Mapping[str, str] = os.environ
) -> int:
    """`keep FILE` or `compare BEFORE AFTER`; `keep` reads the sealed daily door of the data
    folder unless a door is given, and says so, writing nothing, when there is no history."""
    match argv:
        case ["keep", out]:
            if door is None:
                home = Path(env["KESTREL2_DATA"])
                if not store.files(history_bars.database(home))[store.DAILY].is_file():
                    sys.stdout.write(f"could not tell: there is no history database at {home}\n")
                    return 1
                door = history_bars.Daily(history_bars.database(home), sealed=True)
            return _keep(Path(out), door)
        case ["compare", before, after]:
            return _compare(Path(before), Path(after))
        case _:
            raise ValueError(f"usage: keep FILE, or compare BEFORE AFTER; not {' '.join(argv)}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
