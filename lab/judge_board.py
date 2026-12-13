"""judge_board - A STRATEGY'S SETTINGS AND MARKS, DATED BEFORE IT IS FIRST JUDGED.

Each strategy on the board files its settings and every rung's marks with the day they were written.
A file dated on or after the strategy's first run, or none at all, is refused by its name,
so a setting changed after a run cannot go unseen."""

from __future__ import annotations

from datetime import date
from typing import NamedTuple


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
