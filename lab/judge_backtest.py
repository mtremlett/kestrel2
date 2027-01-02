"""judge_backtest - every strategy of the library run once through the judge's own book, resumably.

No second engine: each name is prepared by the board's own hands (its prices, checks, decisions
and how it trades) and booked by `Holdings.book`. The rungs are never asked: a card that decides
from a close is booked at both its fills, the worse account kept (`_card`). One account is one
file under `out`, kept as it finishes with the marks of all it turns on: the code (with Python and
numpy), every line of prices read, and a card's own files (`_own_mark`); one whose marks no longer
hold is run again, never mixed in. A refusal is never kept: it can turn on the day and on a card's
state. No other input counts: KESTREL2_DATA only names the folder, and no count, try or answer
kept by the judge is read."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import sys
import time
from collections import Counter
from collections.abc import Callable, Generator, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import closing
from dataclasses import replace
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    batch,
    card_board,
    card_freeze,
    card_rows,
    history_bars,
    judge,
    judge_again,
    judge_book,
    judge_job,
    judge_london,
    search_door,
    universe,
)
from lab import judge_board as jb
from lab.bills import RATE_LINE
from lab.card_anchors import DATE_LISTS
from lab.judge_holdings import Holdings
from lab.verdict_parts import _keep

WORKERS_MOST = 4  #: processes: this PC is shared with the desk
Door = Callable[[Line], Sequence[Bar]]
Opener = Callable[[], Door]  #: makes a process's own price door; picklable for more than one
Result = dict[str, Any]


def library() -> tuple[str, ...]:
    """Every name the board can be asked to hold, each once."""
    return tuple(
        dict.fromkeys((*jb.askable(), *sorted({*card_board.names(), *search_door.names()})))
    )


#: files the judging loads by name at listing time, one prefix each
BY_NAME = ("rung_", "judge_rung_", "search_rule_", "block_")


def _imports(path: Path, root: Path) -> set[Path]:
    """The research and desk files one Python file imports, at its top or inside a function."""
    found: set[Path] = set()
    for node in ast.walk(ast.parse(path.read_bytes())):  # bounded: one source file
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level:
            raise ValueError(f"{path.name}: a relative import hides a file from the code mark")
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        else:
            continue
        for name in names:
            base = root.joinpath(*name.split("."))
            found |= {f for f in (base.with_suffix(".py"), base / "__init__.py") if f.is_file()}
    return found


def _judged(root: Path) -> list[Path]:
    """Every research and desk file the judging reads: the modules it loads, those they import in
    turn, and each file of the two folders that is not Python."""
    folders = [root / "lab", root / "desk"]
    every = sorted(p for d in folders for p in d.glob("**/*") if p.is_file())
    every = [p for p in every if "__pycache__" not in p.parts]
    todo = (
        [Path(__file__).resolve()]
        + [p for p in every if p.parent == root / "lab" and p.name.startswith(BY_NAME)]
        + [p for p in every if p.parent == root / "desk" and p.name.startswith("eponymous_")]
    )
    loaded: set[Path] = set()
    while todo:
        path = todo.pop()
        if path not in loaded:
            loaded.add(path)
            todo += _imports(path, root)
    return [p for p in every if p.suffix != ".py" or p in loaded]


def code_mark() -> str:
    """A digest of the files the judging reads, the number library and the book's settings."""
    root = Path(__file__).resolve().parent.parent
    made = f"{platform.python_version()} {np.__version__} {judge.CAPITAL} {judge_book.Costs()}"
    told = hashlib.sha256(made.encode())
    for path in _judged(root):
        name = path.relative_to(root).as_posix().encode()
        told.update(name + b"\0" + path.read_bytes())  # bounded: source files
    return told.hexdigest()


class Read:
    """A process's price door, each line read once, noting what each name read and its digest."""

    def __init__(self, door: Door) -> None:
        self._once = judge_job.Once(door)
        self._marks: dict[tuple[Line, bool], str] = {}
        self.asked: dict[tuple[Line, bool], str] = {}

    def mark(self, line: Line, traded: bool) -> str:
        """The digest of one line's bars as served now, or of the door's refusal of it."""
        if (line, traded) not in self._marks:
            try:
                bars = self._once.traded(line) if traded else self._once(line)
                text = repr(tuple(bars))
            except (ValueError, KeyError) as why:
                text = f"lacking: {why}"
            self._marks[line, traded] = hashlib.sha256(text.encode()).hexdigest()
        return self._marks[line, traded]

    def __call__(self, line: Line) -> Sequence[Bar]:
        self.asked[line, False] = self.mark(line, False)
        return self._once(line)

    def traded(self, line: Line) -> Sequence[Bar]:
        """The line's bars as traded."""
        self.asked[line, True] = self.mark(line, True)
        return self._once.traded(line)


def _booked(holdings: Holdings) -> Result:
    """The judge's own account of what a strategy held, and its trades."""
    book = holdings.book(judge.CAPITAL, judge_book.Costs())
    held = np.array(book.held, dtype=np.int64)
    moved = np.diff(held, axis=0, prepend=np.zeros_like(held[:1]))
    return {
        "capital": judge.CAPITAL,
        "days": [day.isoformat() for day in holdings.days],
        "equity": list(book.equity),
        "returns": book.returns.tolist(),
        #: day's row, line's column (the judge's own order), shares bought (+) or sold (-)
        "trades": [
            [int(d), int(n), int(moved[d, n])] for d, n in zip(*moved.nonzero(), strict=False)
        ],
    }


def _card(name: str, door: Read) -> Result:
    """A faithful card's account at its own fill; for one that decides from a close, the worse of
    that and the next open's, by the money left at the end. The ladder chooses between the two by
    its verdict (`judge_again.stand`), which asks every rung, so the two are booked here instead."""
    if why := card_board.gate(name):
        return {"refused": f"{name}: {why}"}
    served, row = judge_london.Door(door), card_rows.one(name, card_rows.CARDS)
    try:
        fills = [card_board.read(name, served)]
        if not judge_again._at_own_close_alone(row):
            fills.append(judge_again._at_next_open(row, served, fills[0]))
    except card_board.Waits as lacks:
        return {"refused": f"{name}: {lacks}"}
    except ValueError as fault:  #: a history the row cannot be read on
        return {"refused": str(fault)}
    made = []
    for fed in fills:
        fed.register(name)  #: where its holdings are read from
        made.append(_booked(Holdings(name, fed.closes, fed.days)))
    return min(made, key=lambda account: float(account["equity"][-1]))


def one(name: str, door: Read) -> Result:
    """One strategy's account: a card's by `_card`, any other's by the judge's command run to the
    point of judging, where its own holdings are booked instead; one refused keeps its words."""
    if name in card_board.names():
        return _card(name, door)
    got: list[Holdings] = []

    #: a row is booked from these three, as `jb._costed` books it: its fill is the registered
    #: rule's (`Holdings.how`); the rest handed over is words and volumes only told, never priced
    def take(names: tuple[str, ...], closes: Any, days: Any, *_: Any, **__: Any) -> tuple[str, ...]:
        got.append(Holdings(names[0], closes, days))
        return ()

    try:
        rows = jb.command(door, date.today(), only=name, take=take)
    except jb.Refused as why:
        return {"refused": str(why)}
    if not got:
        return {"refused": " ".join(rows)}
    return _booked(got[0])


def _piece(out: Path, name: str) -> Path:
    return out / f"{hashlib.sha256(name.encode()).hexdigest()[:24]}.json"


def _own_mark(name: str) -> str:
    """A digest of the files a card's own answer reads: its row, the frozen rows, the date lists."""
    if name not in card_board.names():
        return ""
    files = (card_rows.CARDS / f"{name}.toml", card_freeze.FROZEN_ROWS, *DATE_LISTS.glob("*.toml"))
    told = b"\0".join(path.read_bytes() for path in sorted(files))  # bounded: a row, short lists
    return hashlib.sha256(told).hexdigest()


def _listed(symbol: str, venue: str) -> Line | None:
    """The listed line, its dividends-in twin, or the short rate, that a kept result names."""
    for line in (*universe.UNIVERSE, RATE_LINE):
        if (line.symbol, line.venue) == (symbol.removesuffix(TAG), venue):
            return replace(line, symbol=symbol)
    return None


def _kept(out: Path, name: str, code: str, door: Read) -> Result | None:
    """The name's finished account, only while all it turns on (the module's marks) is unchanged."""
    path = _piece(out, name)
    if not path.exists():
        return None
    piece = json.loads(path.read_text(encoding="utf-8"))  # bounded: one strategy's account
    if (piece["name"], piece["code"], piece["own"]) != (name, code, _own_mark(name)):
        return None
    for symbol, venue, traded, mark in piece["read"]:
        line = _listed(symbol, venue)
        if line is None or door.mark(line, traded) != mark:
            return None
    return dict(piece["result"])


def _make(out: Path, name: str, code: str, door: Read) -> tuple[Result, float]:
    """Run one name; an account's file is written whole or not at all, a refusal's never."""
    door.asked, started, own = {}, time.monotonic(), _own_mark(name)
    result = one(name, door)
    seconds = time.monotonic() - started
    read = [(line.symbol, line.venue, traded, mark) for (line, traded), mark in door.asked.items()]
    piece = {"name": name, "code": code, "own": own, "read": read, "seconds": seconds}
    if "refused" in result:
        _piece(out, name).unlink(missing_ok=True)
    else:
        _keep(_piece(out, name), json.dumps(piece | {"result": result}))
    return result, seconds


_DOOR: list[Read] = []  #: a worker process's one door


def _start(opener: Opener) -> None:
    _DOOR.append(Read(opener()))


def _work(out: Path, name: str, code: str) -> tuple[Result, float]:
    return _make(out, name, code, _DOOR[0])


def _outcomes(
    todo: Sequence[str], opener: Opener, door: Read, out: Path, code: str, workers: int
) -> Generator[tuple[str, Callable[[], tuple[Result, float]]], None, None]:
    """Each name still to run with the call that answers for it, as each is ready; a run stopped
    here drops the names not yet started, and the finished ones are already on disk."""
    if workers == 1:
        for name in todo:
            yield name, partial(_make, out, name, code, door)
    elif todo:
        pool = ProcessPoolExecutor(workers, initializer=_start, initargs=(opener,))
        try:
            asked = {pool.submit(_work, out, name, code): name for name in todo}
            for future in as_completed(asked):
                yield asked[future], future.result
        finally:
            pool.shutdown(cancel_futures=True)


def _reason(name: str, result: Result) -> str:
    """Why a name was refused, in the refusal's own words less its name, so that like ones count
    together."""
    return str(result["refused"]).replace(f"{name}: ", "").replace(f"{name} is refused: ", "")


def _told(got: dict[str, Result], seconds: float) -> str:
    """The run's last line: how many names came to what, and each reason refused, commonest
    first."""
    why = Counter(_reason(name, result) for name, result in got.items() if "refused" in result)
    failed = sum("failed" in result for result in got.values())
    return (
        f"{len(got)} names: {len(got) - why.total() - failed} backtested, {why.total()} refused, "
        f"{failed} failed, {seconds:.1f}s"
        + "".join(f"; refused {many}: {reason}" for reason, many in why.most_common())
    )


def run(
    names: Sequence[str],
    opener: Opener,
    out: Path,
    workers: int = 1,
    say: Callable[[str], object] = lambda _: None,
) -> dict[str, Result]:
    """Each name's account by name, in the order named: kept ones given back, the rest run and
    kept one by one. A name that faults is `failed`, is not kept and is run again next time."""
    if not 1 <= workers <= WORKERS_MOST:
        raise ValueError(f"one to at most {WORKERS_MOST} processes, not {workers}")
    out.mkdir(parents=True, exist_ok=True)
    code, door = code_mark(), Read(opener())
    found = {name: _kept(out, name, code, door) for name in dict.fromkeys(names)}
    got = {name: result for name, result in found.items() if result is not None}
    todo = [name for name in found if name not in got]
    say(f"{len(got)} kept, {len(todo)} to run")

    with closing(_outcomes(todo, opener, door, out, code, workers)) as outcomes:
        for name, call in outcomes:
            answer = batch.attempt(call)  #: one strategy's fault ends only itself
            if isinstance(answer, Exception):
                got[name], said = {"failed": f"{type(answer).__name__}: {answer}"}, "FAILED"
            else:
                got[name], seconds = answer
                said = f"{seconds:.2f}s"
                if "refused" in got[name]:
                    said += f" refused: {_reason(name, got[name])}"
            say(f"{len(got)}/{len(found)} {name}: {said}")
    return {name: got[name] for name in found}


def main(argv: Sequence[str]) -> None:
    """`python -m lab.judge_backtest OUT [NAME ...] [--workers N]`, prices from KESTREL2_DATA,
    the last year sealed; nothing is judged, counted or written outside OUT."""
    asked = argparse.ArgumentParser(prog="lab.judge_backtest")
    asked.add_argument("out", type=Path)
    asked.add_argument("names", nargs="*")
    asked.add_argument("--workers", type=int, default=WORKERS_MOST)
    args = asked.parse_args(argv)
    data = Path(os.environ["KESTREL2_DATA"])
    if args.out.resolve().is_relative_to(data.resolve()):
        sys.exit("refused: results are not written into the data folder")
    started = time.monotonic()
    got = run(
        args.names or library(),
        partial(history_bars.reader, data, sealed=True),
        args.out,
        args.workers,
        partial(print, flush=True),
    )
    sys.stdout.write(_told(got, time.monotonic() - started) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
