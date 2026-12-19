"""The nightly smoke test: every strategy in the rule book is asked for its signals, and
those that gave none or crashed are listed by name and kept, a line a run. A strategy on
either list on each of the last three recorded nights is red."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import partial
from pathlib import Path

from lab import batch, rulebook

RED_AFTER = 3  #: recorded nights running


@dataclass(frozen=True)
class Night:
    """One night's answer: the silent, the crashed with what they said, and the red."""

    silent: tuple[str, ...]
    crashed: tuple[tuple[str, str], ...]
    red: tuple[str, ...]


def night(signals: Callable[[str], int], record: Path, day: date) -> Night:
    """Ask every strategy how many signals it has, keep the night on `record` and judge it.
    A day run again replaces its earlier run."""
    silent: list[str] = []
    crashed: list[tuple[str, str]] = []
    for name in sorted(rulebook.rules()):
        got = batch.attempt(partial(signals, name))
        if isinstance(got, Exception):
            crashed.append((name, f"{type(got).__name__}: {got}"))
        elif got == 0:
            silent.append(name)
    failed = sorted([*silent, *(name for name, _ in crashed)])
    with record.open("a", encoding="utf-8") as out:
        out.write(json.dumps({"day": day.isoformat(), "failed": failed}) + "\n")
    with record.open(encoding="utf-8") as kept:
        nights = {row["day"]: set(row["failed"]) for row in map(json.loads, kept)}
    last = [nights[d] for d in sorted(nights) if d <= day.isoformat()][-RED_AFTER:]
    red = set.intersection(*last) if len(last) == RED_AFTER else set()
    return Night(tuple(silent), tuple(crashed), tuple(sorted(red)))
