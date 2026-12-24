"""judge_filed - EACH STRATEGY'S SETTINGS AND EVERY RUNG'S MARKS AS WRITTEN DOWN, WITH THEIR DAY.

A file missing, or dated on or after its strategy's first run, is refused by name, and so is a
setting or a mark in the code that differs from its file: none changed after a run goes unseen."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date
from typing import NamedTuple

from lab import judge, judge_strategies
from lab.judge_strategies import THE_FOUR

FILED = date(2026, 12, 13)  #: the day the settings and marks were filed, as on main


class Filed(NamedTuple):
    """One strategy's file: its settings and each rung's marks, with the day they were written."""

    strategy: str
    written: date
    settings: tuple[tuple[str, float], ...]
    marks: tuple[tuple[str, tuple[tuple[str, float], ...]], ...]  #: rung -> its marks


class Refused(ValueError):
    """A strategy whose file is missing, or dated no earlier than its first run."""


def accept(files: dict[str, Filed], first_runs: dict[str, date]) -> dict[str, Filed]:
    """The files of every strategy that has run, each dated before its first run, else refused."""
    for name, ran in sorted(first_runs.items()):
        filed = files.get(name)
        if filed is None:
            raise Refused(f"{name}: no settings or marks on file before its first run, {ran}")
        if filed.written >= ran:
            raise Refused(f"{name}: file dated {filed.written}, not before its first run, {ran}")
    return files


FILED_SETTINGS = (  #: as written down on `FILED`: sessions of look-back, as plain figures
    ("blend 21", 21.0),
    ("blend 63", 63.0),
    ("blend 252", 252.0),
    ("dual", 252.0),
    ("average", 210.0),
    ("rank 63", 63.0),
    ("rank 126", 126.0),
    ("rank 252", 252.0),
)
#: each rung's marks as written down on `FILED`; years, survival and stress as frozen when they
#: landed (#5484 14 Dec, #5618 15 Dec, 20 Dec; span 20 Dec), filed when the door came to ask them;
#: the market's as frozen on its own strategy markets, filed 21 Dec
FILED_MARKS: tuple[tuple[str, tuple[tuple[str, float], ...]], ...] = (
    ("span", (("lacked", 0.0),)),
    ("costs", (("floor", 0.0),)),
    ("luck", (("mark", 3.16),)),
    ("years", (("floor", 0.0), ("worst", -2.0))),
    ("survival", (("limit", 0.15),)),
    ("stress", (("most", 0.65),)),
    ("alive", (("sessions", 252.0),)),
    ("walk", (("mark", 3.16),)),
    ("command", (("refused", 0.0),)),
    ("chance", (("beaten", 0.99),)),
    ("market", (("left", 2.0),)),
)


def filed(names: Iterable[str] = tuple(THE_FOUR)) -> dict[str, Filed]:
    """Each strategy's settings and rungs' marks as written on `FILED`, not read from the code."""
    return {name: Filed(name, FILED, FILED_SETTINGS, FILED_MARKS) for name in names}


def live(names: Iterable[str] = tuple(THE_FOUR)) -> dict[str, Filed]:
    """Each strategy's settings and the rungs' marks as they stand in the code now."""
    ss = judge_strategies
    settings = (
        *((f"blend {lag}", float(lag)) for lag in ss.BLEND),
        ("dual", float(ss.DUAL)),
        ("average", float(ss.AVERAGE)),
        *((f"rank {lag}", float(lag)) for lag in ss.RANK),
    )
    marks = tuple((r.name, r.marks) for r in judge.WRITTEN)
    return {name: Filed(name, FILED, settings, marks) for name in names}


def _items(file: Filed) -> Counter[tuple[str, float]]:
    """Every setting, rung and mark of a file, each counted, so a repeat or an added rung shows."""
    out = [(f"setting {k}", v) for k, v in file.settings]
    for rung, marks in file.marks:
        out.append((f"rung {rung}", 0.0))
        out += [(f"{rung} mark {k}", v) for k, v in marks]
    return Counter(out)


def agree(files: dict[str, Filed], now: dict[str, Filed]) -> None:
    """Refused, naming the strategy and setting or mark, where the code differs from its file."""
    for name, was in files.items():
        asked, got = _items(was), _items(now[name])
        for key in sorted({k for k, _ in (asked - got) | (got - asked)}):
            filed_v = next((v for k, v in sorted(asked.elements()) if k == key), None)
            now_v = next((v for k, v in sorted(got.elements()) if k == key), None)
            raise Refused(f"{name}: {key} is {now_v}, filed {filed_v}")
