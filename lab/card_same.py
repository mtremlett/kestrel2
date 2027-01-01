"""card_same - THE FROZEN ROWS' HOLDINGS AND TRADES KEPT AND COMPARED, BEFORE AND AFTER A CHANGE.

`kept` takes each row's holdings and how it trades them, a day by line, and keeps one digest per
session before the sealed last year: its funds with their weights, the prices it is closed and
filled at, whether it fills at the close, its sum, the days it may trade and whether it has warmed
up. The record also names each series of bars read, as traded or with dividends, with a digest of
its own. `compare` says for each row the same, moved from its first differing session (a new try),
or in one record alone. Two records are refused where a series both read differs, and where they
share no series. No return, rung or verdict is worked out.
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

Grid = NDArray[np.int64]


@dataclass(frozen=True)
class Trades:
    """A row on its days, a line each: its decisions, its closes, and how it trades them."""

    days: tuple[date, ...]
    funds: tuple[str, ...]
    decided: Grid
    closes: Grid
    same_close: bool  #: whether it trades at the close it decides on
    fills: Grid | None  #: the price each day's trades are done at, None when at the close
    fixed: bool  #: whether its sum is the same cash each trade
    decides: NDArray[np.bool_] | None  #: the days it may trade, None when every day
    warm: int  #: the sessions it needs before it can decide, from its first day


Holdings = dict[str, Trades]


@dataclass(frozen=True)
class Kept:
    """The series of bars read, each with a digest, and per row each kept session's digest."""

    series: dict[str, str]
    rows: dict[str, tuple[tuple[date, str], ...]]

    def text(self) -> str:
        """The record as plain text: a line per series, then a line per row session."""
        lines = [f"series {h} {n}" for n, h in sorted(self.series.items())]
        lines += [
            f"{n} {d.isoformat()} {h}" for n, row in sorted(self.rows.items()) for d, h in row
        ]
        return "\n".join(lines) + "\n"

    @classmethod
    def parse(cls, text: str) -> Kept:
        """Read a record back from its text."""
        series: dict[str, str] = {}
        rows: dict[str, list[tuple[date, str]]] = {}
        for line in text.splitlines():
            if line.startswith("series "):
                _, digest, name = line.split(" ")
                series[name] = digest
            else:
                name, day, digest = line.split(" ")
                rows.setdefault(name, []).append((date.fromisoformat(day), digest))
        return cls(series, {n: tuple(r) for n, r in rows.items()})


def kept(holdings: Holdings, series: Mapping[str, str], sealed: date) -> Kept:
    """Keep a digest of each session of each row, never the sealed day or after."""
    rows = {}
    for name, t in holdings.items():
        shape = t.decided.shape
        if len(t.days) != shape[0]:
            raise ValueError(f"row {name}: {len(t.days)} days but {shape[0]} lines of holdings")
        if len(t.funds) != shape[1]:
            raise ValueError(f"row {name}: {len(t.funds)} fund names for {shape[1]} columns")
        if t.closes.shape != shape:
            raise ValueError(f"row {name}: closes of {t.closes.shape} for holdings of {shape}")
        rows[name] = tuple((d, _digest(t, i)) for i, d in enumerate(t.days) if d < sealed)
    return Kept(dict(series), rows)


def _digest(t: Trades, at: int) -> str:
    """One session's digest: its funds and weights, its closes, how it trades and whether it has
    warmed up, so a change of fill, price, sum, days or warm-up reads as a move."""
    named = "\0".join(t.funds).encode() + b"\0"
    weights = np.ascontiguousarray(t.decided[at]).tobytes()
    closes = np.ascontiguousarray(t.closes[at]).tobytes()
    fills = b"at the close" if t.fills is None else np.ascontiguousarray(t.fills[at]).tobytes()
    decides = "-" if t.decides is None else str(bool(t.decides[at]))
    how = f"{t.same_close}|{t.fixed}|{decides}|{at >= t.warm}".encode()
    return hashlib.sha256(named + weights + closes + fills + how).hexdigest()[:16]


def _funds(name: str) -> tuple[str, ...]:
    """The funds a row's holdings are the columns of, in the board's own order: the market first,
    the row's other funds, cash last, as `card_board.read` lays them out. Copied, not shared:
    `card_board.py` is in every row's frozen mark, so an edit there would stop them all."""
    row = card_rows.one(name, card_rows.CARDS)
    others = (f for f in row.lines if f not in (card_board.MARKET, card_board.CASH))
    return (card_board.MARKET, *others, card_board.CASH)


def compare(before: Kept, after: Kept) -> dict[str, str]:
    """Say for each row whether any holding or trade moved, and from which session. Only the
    series both records read are compared: a differing one, or no shared one, is refused."""
    shared = sorted(before.series.keys() & after.series.keys())
    if not shared:
        raise ValueError("no series in common: the two records are not compared")
    if differ := [n for n in shared if before.series[n] != after.series[n]]:
        raise ValueError(f"bars differ in {', '.join(differ)}: not compared")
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
    """A price door that keeps every bar it serves, by its venue and symbol, for the digests."""

    door: card_board.Door
    sent: dict[str, set[str]]

    def __post_init__(self) -> None:
        if traded := getattr(self.door, "traded", None):  #: only a door that serves them
            self.traded: card_board.Door = _Served(traded, self.sent)

    def __call__(self, line: Line) -> Sequence[Bar]:
        bars = self.door(line)
        self.sent.setdefault(f"{line.venue}:{line.symbol}", set()).add(repr(list(bars)))
        return bars


def _keep(out: Path, door: card_board.Door) -> int:
    """Each frozen row's holdings before the seal, named by the bars served; a row that waits for
    data is named with its reason and left out."""
    frozen = tomllib.loads(
        card_freeze.FROZEN_ROWS.read_text(encoding="utf-8")  # bounded: the batch, a few dozen rows
    )["rows"]
    sent: dict[str, set[str]] = {}
    served = judge_london.Door(_Served(door, sent))
    holdings: Holdings = {}
    for name in sorted(frozen):
        try:
            fed = card_board.read(name, served)
        except card_board.Waits as lacks:
            sys.stdout.write(f"{name}: {lacks}\n")
            continue
        whole = fed if fed.whole is None else fed.whole
        how = whole.how
        holdings[name] = Trades(
            days=whole.days,
            funds=_funds(name),
            decided=whole.decided,
            closes=whole.closes,
            same_close=whole.same_close,
            fills=None if how is None else how.fills,
            fixed=how is not None and how.fixed,
            decides=None if how is None else how.decides,
            warm=whole.warm,
        )
    if not holdings:
        sys.stdout.write("could not tell: no row was read, so no record is written\n")
        return 1
    #: each answer once: a change that asks for a line more often has not changed the bars
    series = {
        n: hashlib.sha256("\n".join(sorted(bars)).encode()).hexdigest()[:16]
        for n, bars in sent.items()
    }
    try:
        record = kept(holdings, series, sealed=history_bars.SEALED_TO + timedelta(1))
    except ValueError as refused:  #: a row's days, holdings and fund names do not fit
        sys.stdout.write(f"{refused}; no record is written\n")
        return 1
    out.write_text(record.text(), encoding="utf-8")
    sys.stdout.write(f"{out}: {len(holdings)} rows kept, {len(series)} series read\n")
    return 0


def _compare(before: Path, after: Path) -> int:
    """Each row's word, or the refusal when the two records cannot be compared."""
    first = Kept.parse(before.read_text(encoding="utf-8"))  # bounded: one record, fixed by the seal
    second = Kept.parse(after.read_text(encoding="utf-8"))  # bounded: one record, fixed by the seal
    try:
        said = compare(first, second)
    except ValueError as refused:  #: the only refusals `compare` makes: no series, or bars differ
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
