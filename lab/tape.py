"""tape - THE LADDER'S EXPENSIVE STAGE, KEPT (R-RUNNER-118): a rule's trades on a line, one file
each (a cell's shuffles, one file a run of them: `resamples`), stored compressed, keyed by
what made them (rule's code, engine's, bars), so an edited rung runs no simulation. Written
whole or not at all, and once: aside, forced to disk, then given its name if none has it.

ONE SIMULATION PER LINE (R-RUNNER-169): a rule is run once on a line, from its first bar to its
last, and every window (the first rung's, each fold's) is cut from that tape by date. A rule sees
no bar after the one it decides on (the future-blind property test), so the cut is the record the
window's own run would give: trades bought inside it, one still held at its end unsold.

THE RATES ARE NOT IN THE KEY (#398): a tape holds trades, not money; costs, capital and rates
price it afterwards in the rungs, so a change of settings re-prices the kept tape and simulates
nothing."""

from __future__ import annotations

import ast
import hashlib
import os
import pickle
import zlib
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any, TypeVar, cast

from desk.store import Bar
from lab import cell, rulebook
from lab.cell import Cell, Record, Trade
from lab.spec import SpecRule

FOLDER = "tapes"
Run = Callable[[Cell, Sequence[Bar]], Record]
T = TypeVar("T")


def _own_text(source: bytes, mine: type, others: set[str]) -> bytes:
    """The module's source with the top-level classes of the other rules cut out; a rule class
    not defined at the top level (made at run time) keys by the whole module."""
    tree = ast.parse(source)
    top = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    if mine.__name__ not in top:
        return source
    lines = source.splitlines(keepends=True)
    for name in others & top.keys():
        node = top[name]
        last = node.end_lineno or node.lineno
        first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
        lines[first - 1 : last] = [b""] * (last - first + 1)
    return b"".join(lines)


def code_of_rule(
    strategy: str, root: Path = cell.ROOT, folder: Path | None = None, book: Path | None = None
) -> str:
    """sha256 of the files the rule's module reaches, its own file without the other rules'
    classes, and for a rule made from a catalogue row that row as written (T1): an edited param
    is a new key. A class named as its own is never cut: every row's rule is a `SpecRule`, made
    from the one class that runs it. A Windows line ending is not a change."""
    known, mine = rulebook.rules(folder), rulebook.rule(strategy, folder)
    module = mine.__module__
    others = {c.__name__ for c in known.values() if c.__module__ == module} - {mine.__name__}
    digest = hashlib.sha256()
    for path in cell.reached(root, module):
        data = (root / path).read_bytes()  # bounded: one source file of the code
        if path == module.replace(".", "/") + ".py":
            data = _own_text(data, mine, others)
        digest.update(data.replace(b"\r\n", b"\n") + b"\0")
    if issubclass(mine, SpecRule):  #: its trades are its row's: the row is its code too
        digest.update(rulebook.row(strategy, book))
    return digest.hexdigest()


@cache
def rule_code(strategy: str) -> str:
    """sha256 of the code of the rule's module (its siblings' classes cut) and what it reaches."""
    return code_of_rule(strategy)


def kept(folder: Path, run: Run, code_of: Callable[[str], str] = rule_code) -> Run:
    """`run` with each answer kept as a tape under folder, read back when held."""

    def tape(c: Cell, bars: Sequence[Bar]) -> Record:
        if not bars:
            return run(c, bars)  #: the cell engine refuses it, in its own words
        whole = Cell(c.strategy, c.line, bars[0].day, bars[-1].day)
        now = cell.key(whole, bars)
        text = "\n".join((code_of(c.strategy), now.code, now.data, str(whole)))
        path = folder / f"{hashlib.sha256(text.encode()).hexdigest()}.tape"
        if path.exists():  # our own file, written whole by this module
            held = Record(now, *_load(path))
        else:
            held = run(whole, bars)
            _write(path, (held.bars, held.trades))
        return _cut(c, held, bars)

    return tape


def _cut(c: Cell, whole: Record, bars: Sequence[Bar]) -> Record:
    """The record of the window c from the tape of the whole line."""
    inside = sum(1 for bar in cell.shown(c, bars) if bar.day >= c.start)
    if not inside:
        raise ValueError(f"{c}: no bars in the window")
    trades = (
        Trade(t.bought, t.sold if t.sold is not None and t.sold <= c.end else None)
        for t in whole.trades
        if c.start <= t.bought <= c.end
    )
    return Record(cell.key(c, bars), inside, tuple(trades))


def _load(path: Path) -> Any:
    """What `_write` kept: one rule on one line, a cell's resamples or its first rung."""
    raw = path.read_bytes()  # bounded: as above
    return pickle.loads(zlib.decompress(raw))  # noqa: S301 - our own file, written by `_write`


def _write(path: Path, held: object) -> None:
    """A tape written whole or not at all: aside, forced to disk, then named, if no worker named
    the same one first: never replaced, as Windows refuses that while another reads it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    aside = path.with_suffix(f".{os.getpid()}.new")  #: workers of a pass may share a tape
    packed = zlib.compress(pickle.dumps(held))
    aside.unlink(missing_ok=True)  #: one a killed worker left may be a live tape's second name
    with aside.open("wb", buffering=0) as out:
        out.write(packed)
        os.fsync(out.fileno())
    try:
        os.link(aside, path)
    except FileExistsError:
        pass  #: the same tape: its name is the hash of all that made it
    finally:
        aside.unlink()


#: The tapes' folder and the engine they keep, while `on` holds: the innermost block's last,
#: the bare engine the outermost one's (a nested block's engine is a kept one).
_ON: list[tuple[Path, Run]] = []


def remembered(text: str, judge: Callable[[], T]) -> T:
    """What `judge` answers, kept while tapes are on under the hash of `text`; a raise is not."""
    if not _ON:
        return judge()
    path = _ON[-1][0] / f"{hashlib.sha256(text.encode()).hexdigest()}.first"
    if path.exists():
        return cast(T, _load(path))
    _write(path, held := judge())
    return held


def _part(whole: Path, at: int) -> Path:
    """The file of a cell's shuffles from the place `at` on: the first has the plain name."""
    return whole.with_suffix(f".{at}.shuffles") if at else whole


@contextmanager
def resamples(c: Cell, bars: Sequence[Bar], drawn: str) -> Iterator[Run]:
    """A run for the cell's resampled histories (the shuffle rung's), its n-th call answered
    from the n-th of the cell's tape (S5): keyed by the rule's code, the engine's, the
    cell's own bars and how its histories are `drawn` (the order's seed, the drawing code), since
    a history is a pure function of those and its place: none is hashed to find it (O410). What
    was run is kept as the block ends, even broken off, as a part named by the place it starts at:
    a part is never written over; with no tapes on, each history is run."""
    if not _ON:
        yield lambda c, history: cell.run(c, history)
        return
    folder, run = _ON[-1][0], _ON[0][1]
    now = cell.key(c, bars)
    text = "\n".join(("resamples", rule_code(c.strategy), now.code, now.data, str(c), drawn))
    whole = folder / f"{hashlib.sha256(text.encode()).hexdigest()}.shuffles"
    held: list[tuple[str, int, tuple[Trade, ...]]] = []
    while (path := _part(whole, len(held))).exists():  # our own files, none ever empty
        held += _load(path)
    had, asked = len(held), [0]

    def resampled(c: Cell, history: Sequence[Bar]) -> Record:
        at, asked[0] = asked[0], asked[0] + 1
        if at < len(held):
            return Record(replace(now, data=held[at][0]), held[at][1], held[at][2])
        made = run(c, history)
        held.append((made.key.data, made.bars, made.trades))
        return made

    try:
        yield resampled
    finally:
        if held[had:]:  #: every entry answers only its own history, so a part is safe to keep
            _write(_part(whole, had), held[had:])


@contextmanager
def on(folder: Path) -> Iterator[None]:
    """`cell.run` keeps tapes under folder for the length of the block."""
    before = cell.run
    cell.run = kept(folder, before)  # type: ignore[assignment]  # the one place it is swapped
    _ON.append((folder, before))
    try:
        yield
    finally:
        _ON.pop()
        cell.run = before
