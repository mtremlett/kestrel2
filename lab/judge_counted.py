"""judge_counted - WHICH LADDER GAVE AN ANSWER, AND WHETHER THAT LADDER'S PASS RATES WERE COUNTED.

The mark is a digest of the ladder's own files: every rung's, the final judge's and what they judge
by, never the strategies judged nor the count itself. `judge_rates` keeps each count here under the
mark it counted; the board reads the newest one of its own mark. A ladder with no count since a
rung last changed, or whose newest count missed a frozen band, is not proven."""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import NamedTuple

from lab import judge_book, judge_rung

KEPT_COUNTS = Path("judge", "rates.jsonl")  #: the kept counts, under KESTREL2_DATA
FOLLOWED = ("lab", "desk")  #: the packages a proof's making is followed through
MARK_SHOWN = 12  #: the characters of a mark said in a row
JOIN_FILES = ("lab.judge_final", "lab.judge_board_crash")  #: the join, and the board's crash rung
LADDER_STEMS = (
    "judge",
    "worlds",
    "stress",
)  #: a ladder file's name starts so: `stress` names the crashes
NOT_LADDER = frozenset(  #: the strategies judged and the count: a change to these moves no rung
    {"judge_strategies", "judge_sources", "judge_rates", "judge_counted"}
)


def _any(_: str) -> bool:
    """Every module is followed."""
    return True


def sources(start: Iterable[str], follow: Callable[[str], bool] = _any) -> list[Path]:
    """The source files of the `lab` modules named and every `lab` or `desk` module they import,
    in turn; one whose file name `follow` declines is neither read nor followed."""
    seen: dict[tuple[str, str], Path | None] = {}  #: each module once, whether read or not
    todo = list(start)  #: dotted names; `lab.x` is x.py beside this one, `desk.x` in the desk
    while todo:
        name = todo.pop()
        home, stem = name.split(".")[:2] if "." in name else ("lab", name)
        if (home, stem) in seen:
            continue
        source = Path(__file__).parent.parent / home / f"{stem}.py"
        seen[home, stem] = source if follow(stem) and source.exists() else None
        todo += _imports(source) if seen[home, stem] else ()
    return [source for _, source in sorted(seen.items()) if source]


@cache
def _imports(source: Path) -> tuple[str, ...]:
    """The `lab` and `desk` names one source file imports, parsed once a start however many ask."""
    names: list[str] = []
    tree = ast.parse(source.read_text(encoding="utf-8"))  # bounded: one source file
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(FOLLOWED):
            names += [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        elif isinstance(node, ast.Import):
            names += [a.name for a in node.names if a.name.startswith(FOLLOWED)]
    return tuple(names)


def landed() -> tuple[str, ...]:
    """Every rung whose file is in `lab/`, by name: what a count must have asked."""
    return tuple(m.__name__.removeprefix("lab.judge_rung_") for m in judge_rung.modules())


def _own(stem: str) -> bool:
    """Whether a `lab` file is part of the ladder itself."""
    return stem.startswith(LADDER_STEMS) and stem not in NOT_LADDER


def files() -> tuple[Path, ...]:
    """The ladder's own files, each once: what the mark is a digest of."""
    start = (*(m.__name__ for m in judge_rung.modules()), *JOIN_FILES)
    return tuple(sorted(set(sources(start, _own))))


def digest(paths: Iterable[Path]) -> str:
    """The files by name and text, with the costs every rung charges."""
    whole = hashlib.sha256(repr(judge_book.Costs()).encode())
    for path in paths:
        text = path.read_text(encoding="utf-8")  # bounded: one source file
        whole.update(f"{path.name}\n{text}\0".encode())
    return whole.hexdigest()


@cache
def mark() -> str:
    """The code mark of the ladder this process runs, read once."""
    return digest(files())


class Standing(NamedTuple):
    """The ladder an answer came from, and why its answers are not proven; proven with no why."""

    ladder: str
    why: str = ""

    @property
    def proven(self) -> bool:
        """Its pass rates were counted since a rung last changed, inside every frozen band."""
        return not self.why

    def words(self) -> str:
        """The row's words for its ladder."""
        return f"; ladder {self.ladder[:MARK_SHOWN]} " + (self.why or "counted inside its bands")


def keep(
    data: Path,
    ladder: str,
    rates: Mapping[str, tuple[int, int]],
    faults: Iterable[str],
    at: datetime,
    asked: Iterable[str] | None = None,
) -> None:
    """THE ONE WRITER of a count: the ladder it counted, each kind's passes and trials or better,
    every band it missed and the rungs it asked (none told: every landed one), one line under
    `data`."""
    path = data / KEPT_COUNTS
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"ladder": ladder, "rates": rates, "faults": list(faults), "counted": at.isoformat()}
    row["asked"] = sorted(landed() if asked is None else asked)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")


def standing(data: Path | None) -> Standing:
    """Whether the ladder as it is now is proven by the newest count of it kept under `data`; with
    no folder no count can be read, so it is not."""
    ladder, last = mark(), None
    if data is not None and (data / KEPT_COUNTS).exists():
        with (data / KEPT_COUNTS).open(encoding="utf-8") as lines:
            for row in map(json.loads, lines):
                last = row if row["ladder"] == ladder else last
    if last is None:
        return Standing(ladder, "not counted since a rung last changed")
    if left := sorted(
        set(landed()) - set(last.get("asked", ()))
    ):  #: a count before RB-377 says none
        return Standing(ladder, f"counted without asking {', '.join(left)}")
    if last["faults"]:
        return Standing(ladder, "counted outside its frozen bands: " + "; ".join(last["faults"]))
    return Standing(ladder)
