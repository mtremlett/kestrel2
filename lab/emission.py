"""The nightly smoke test: every strategy in the rule book is asked for its signals, and
those that gave none or crashed are listed by name and kept, a line a run. A strategy on
either list on each of the last three recorded nights is red.

The command, `python -m lab.emission <records> <data> <day>`, asks every strategy decided on
daily bars over the stored daily prices of the desk's lines and his held ones, names those
decided on shorter bars as not asked, and ends in failure when any is red."""

import json
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from functools import partial
from pathlib import Path

from desk import bars
from desk.lines import LINES, Line
from desk.store import Bar
from lab import batch, history_bars, rulebook, sweep
from lab.universe import WATCHLIST

RED_AFTER = 3  #: recorded nights running


@dataclass(frozen=True)
class Night:
    """One night's answer: the silent, the crashed with what they said, and the red."""

    silent: tuple[str, ...]
    crashed: tuple[tuple[str, str], ...]
    red: tuple[str, ...]


def night(
    signals: Callable[[str], int], record: Path, day: date, names: Iterable[str] | None = None
) -> Night:
    """Ask every strategy (or those of `names`) how many signals it has, keep the night on
    `record` and judge it. A day run again replaces its earlier run."""
    silent: list[str] = []
    crashed: list[tuple[str, str]] = []
    for name in sorted(rulebook.rules() if names is None else names):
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


def stored(home: Path) -> tuple[Callable[[Line], tuple[Bar, ...]], tuple[Line, ...]]:
    """The reader of the daily prices stored under `home`, and the lines asked that hold any."""
    held = history_bars.lines(home, tuple(dict.fromkeys((*LINES, *WATCHLIST))))
    return sweep.reader(home / bars.LIVE), tuple(held)


def main(argv: Sequence[str]) -> int:
    """One night: each daily strategy asked until its first change of position on any line."""
    records, home, day = argv
    read, lines = stored(Path(home))
    if not lines:
        raise ValueError(f"emission: no line holds daily prices under {home}")
    prices = [read(line) for line in lines]
    book, daily = rulebook.rules(), rulebook.daily()

    def signals(name: str) -> int:
        for series in prices:
            rule = daily[name]()
            if any(rule.step(bar, False) for bar in series):  # out of the market until it buys
                return 1
        return 0

    got = night(signals, Path(records) / "emission.jsonl", date.fromisoformat(day), daily)
    said = [f"not asked: {', '.join(sorted(set(book) - set(daily))) or 'none'}"]
    said.append(f"silent: {', '.join(got.silent) or 'none'}")
    said.extend(f"crashed: {name}: {why}" for name, why in got.crashed)
    said.append(f"red: {', '.join(got.red) or 'none'}")
    sys.stdout.write("\n".join(said) + "\n")
    return 1 if got.red else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
