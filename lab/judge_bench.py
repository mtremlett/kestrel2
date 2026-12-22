"""judge_bench - THE PAPER BENCH'S ONE DOOR (root-blocker row 536, his 22 Dec yes): whether a
judged strategy may sit on paper at one share, labelled UNPROVEN.

It sits when its four data checks pass, its gain after plain costs is above nothing, its luck
figure reaches `judge_final.TRIAL_FLOOR` and its market figure `MARKET_FLOOR`. Every other rung
that refused it at its own mark is told beside it and never keeps it off; a check or figure with
no answer keeps it off, named. It reads a kept answer's rungs and changes none: no real-money
answer comes from here, and the whole ladder and the A-GATE stand as they are.

The board asks it of each faithful card's row and keeps what it was told (`keep`), the gain and the
size the final judge named with it, which no other kept answer holds. `kept` asks the door again."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from lab import judge_final

BENCH_LABEL = "UNPROVEN"  #: said on every answer of the bench, on or off
DATA = ("span", "alive", "command", "stress")  #: the data checks, each a gate as its own rung says
MARKET_FLOOR = 1.5  #: the bench's mark for the market figure (his 22 Dec); luck's is the trial's
SEATS = Path("judge", "bench.jsonl")  #: a row an answer of a card's, under KESTREL2_DATA
SAME = ("verdict", "rungs", "ladder")  #: what a seat and the board's newest answer must share
Rungs = Mapping[str, Sequence[object]]  #: a kept answer's rungs: name -> [yes, figure, mark]


class Seat(NamedTuple):
    """The bench's answer: on or not, what keeps it off, the other rungs that refused it."""

    on: bool
    why: tuple[str, ...]  #: each gate that keeps it off, by name
    told: tuple[str, ...]  #: each other rung that refused it at its own mark, never a gate
    label: str = BENCH_LABEL

    def words(self) -> str:
        """The board's row's words for it."""
        return (
            f"; paper bench: {'on' if self.on else 'off, by ' + ', '.join(self.why)}, {self.label}"
        )


def _reaches(answer: Sequence[object] | None, mark: float) -> bool:
    """Whether a rung's kept figure is there and at or over the bench's mark."""
    figure = answer[1] if answer and len(answer) > 1 else None
    return isinstance(figure, int | float) and not isinstance(figure, bool) and figure >= mark


def read(rungs: Rungs, gain: float | None) -> Seat:
    """THE ONE DOOR: the bench's answer for a strategy from its kept rungs and its gain after
    plain costs (None: not known, so off)."""
    why = [name for name in DATA if (rungs.get(name) or [False])[0] is not True]
    why += [] if gain is not None and gain > 0 else ["gain"]
    floors = ((judge_final.LUCK, judge_final.TRIAL_FLOOR), (judge_final.MARKET, MARKET_FLOOR))
    why += [name for name, mark in floors if not _reaches(rungs.get(name), mark)]
    told = sorted(n for n, answer in rungs.items() if n not in DATA and not (answer or [False])[0])
    return Seat(not why, tuple(why), tuple(told))


def keep(data: Path, strategy: str, rungs: Rungs, gain: float, **answer: object) -> Seat:
    """THE ONE WRITER of `SEATS`: the door asked of one answer, and all of it kept: its rungs, its
    `gain` and, as named, its verdict, the size the final judge gave it (halved by its bad years
    where they did), the ladder's code mark and the card's own (`row`). Once while it says the
    same."""
    seat, path = read(rungs, gain), data / SEATS
    row: dict[str, object] = {"strategy": strategy, "rungs": dict(rungs), "gain": gain, **answer}
    mine = [old for old in judge_final._rows(path) if old["strategy"] == strategy]
    if not mine or mine[-1] != row:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
    return seat


def kept(data: Path, strategy: str, answer: Mapping[str, Any]) -> tuple[Seat, dict[str, Any]]:
    """The door asked again of what was kept of the board's newest `answer`, and that row; a
    ValueError when the board kept none for this answer."""
    mine: list[Any] = [r for r in judge_final._rows(data / SEATS) if r["strategy"] == strategy]
    if not mine or any(mine[-1][part] != answer[part] for part in SAME):
        raise ValueError("the board has not asked the bench door of its newest answer")
    return read(mine[-1]["rungs"], mine[-1]["gain"]), mine[-1]
