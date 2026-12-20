"""The path check: each step from the board to a paper ticket asked in order."""

import json
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path


class Broken(Exception):
    """A step of the path that does not answer, with the reason."""


@dataclass(frozen=True)
class Step:
    """One step: its name, its question, and the box that owns its failure."""

    name: str
    ask: Callable[[Path], None]
    owner: str


@dataclass(frozen=True)
class Result:
    """One step asked: whether it answered, its time, why it failed and who owns the failure."""

    name: str
    answered: bool
    seconds: float
    why: str
    owner: str


@dataclass(frozen=True)
class Answer:
    """The walk: the steps asked, in order, and the first broken one if any."""

    asked: tuple[Result, ...]

    @property
    def broken(self) -> str | None:
        """The first step that did not answer."""
        return next((r.name for r in self.asked if not r.answered), None)

    @property
    def whole(self) -> bool:
        """True only when every step asked answered."""
        return self.broken is None


def walk(steps: Sequence[Step], home: Path) -> Answer:
    """Ask each step in order; stop after the first that is broken."""
    asked: list[Result] = []
    for step in steps:
        start = time.perf_counter()
        why = ""
        try:
            step.ask(home)
        except Broken as broken:
            why = str(broken) or "broken without a reason"
        asked.append(Result(step.name, not why, time.perf_counter() - start, why, step.owner))
        if why:
            break
    return Answer(tuple(asked))


def said(answer: Answer) -> str:
    """The one machine-readable answer."""
    return json.dumps(
        {"whole": answer.whole, "broken": answer.broken, "steps": [asdict(r) for r in answer.asked]}
    )


def _unwired(what: str) -> Callable[[Path], None]:
    def ask(_home: Path) -> None:
        raise Broken(what)

    return ask


STEPS = (
    Step(
        "board",
        _unwired("the board's own run is not yet asked by this command"),
        "rungs-judge-path-check-whole-answer",
    ),
    Step(
        "final",
        _unwired("the board never asks the final judge"),
        "rungs-judge-path-check-whole-answer",
    ),
    Step("kept", _unwired("the final answer has no keeper"), "rungs-judge-path-check-whole-answer"),
    Step(
        "agate",
        _unwired("the A-GATE count reads no kept answer"),
        "rungs-judge-path-check-whole-answer",
    ),
    Step(
        "promotion",
        _unwired("promotion reads no kept answer"),
        "rungs-judge-path-check-whole-answer",
    ),
    Step(
        "ticket",
        _unwired("no paper ticket is made from a promoted candidate"),
        "rungs-judge-path-check-whole-answer",
    ),
)


def main() -> int:
    """Walk the real path in a temporary home and print the one answer; a red answer is data."""
    with tempfile.TemporaryDirectory() as home:
        sys.stdout.write(said(walk(STEPS, Path(home))) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
