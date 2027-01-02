"""pooled_run - A FAMILY'S WRITTEN SETTINGS RUN OVER EVERY LINE AT ONCE, SCORED POOLED (RB-858).

Each setting of the family's written set (`pooled_sets.chosen`), under each of his three stops, is
run through the one engine (`cell.family`) on each line's whole bars; the daily gains after costs
are kept for the later years alone, a row a line. Each setting and stop is scored pooled against
the luck mark the count of tries sets. The tries are every setting times every stop; one the
arithmetic cannot call (never in a trade, or flat) is counted but not scored. A line with a bar
of the sealed last year, or
with later days unlike the other lines', is refused by its name. A family written in the rule
book's ranges is handed to the engine in the engine's order (`ENGINE_ORDER`), the numbers it does
not write read from its rule book row, a decimal in tenths; finds and tries keep the written.
Asked for a longer frame (`LONGER_FRAMES`) it reads each line's bars of that frame, only those ended
before the sealed year, lines rowed together by the bars' starts."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from desk.lines import Line
from desk.spans import SPANS, Timed
from desk.store import Bar
from lab import (
    cell,
    grid_finds,
    grid_queue,
    grid_search,
    history_bars,
    judge_luck,
    judge_tries,
    pooled_search,
    pooled_sets,
    rulebook,
    universe,
)
from lab.grid_search import Priced
from lab.presets import STOP_BLOCKS

#: The longer frames the command takes after its first day; with none it reads days.
LONGER_FRAMES = ("1h", "2h", "4h", "1wk")

#: Each family whose written settings follow its rule book ranges, not the engine: the places and
#: numbers the engine reads, in its order (RB-996). Any other family is handed as written.
ENGINE_ORDER: dict[str, tuple[tuple[str, str], ...]] = {
    "williams_r": (("entry", "n"), ("entry", "pct"), ("exit", "pct")),
    "keltner_breakout": (("entry", "n"), ("entry", "atr"), ("entry", "mult")),
    "bb_squeeze_breakout": (("entry", "n"), ("entry", "look"), ("entry", "k")),
    "macd_zero_cross": (("entry", "n"), ("entry", "slow"), ("filter", "n")),
    "cci_trend": (("entry", "n"), ("entry", "level"), ("filter", "n")),
    "cci_mean_revert": (("entry", "n"), ("entry", "level"), ("exit", "level")),
    "ema_distance_revert": (("entry", "n"), ("entry", "pct")),
    "rsi_mean_revert": (("entry", "n"), ("filter", "n"), ("entry", "pct"), ("exit", "pct")),
    "rsi_momentum_ema": (
        *(("filter", "n"), ("stop", "n")),
        *(("entry", "n"), ("entry", "pct"), ("exit", "pct")),
    ),
}


def _tenths(value: int | Decimal) -> int:
    """A whole number as it is; a decimal in tenths, one finer refused."""
    if isinstance(value, int):
        return value
    if (tenths := value.scaleb(1)) != tenths.to_integral_value():
        raise ValueError(f"{value} is finer than the tenths the engine reads")
    return int(tenths)


def handed(family: str, written: pooled_sets.Setting) -> tuple[int, ...]:
    """The written setting as the engine reads it: in its order, the rest from the rule book."""
    if family not in ENGINE_ORDER:
        return cast("tuple[int, ...]", tuple(written))
    spec = rulebook.specs()[family]
    given = {
        (place, param): value
        for (places, param), value in zip(spec.ranges, written, strict=True)
        for place in places.split("+")
    }
    read = (given.get((p, n), spec.params[p][n]) for p, n in ENGINE_ORDER[family])
    return tuple(_tenths(value) for value in read)


def _later(name: str, bars: Sequence[Priced], first: date) -> tuple[date, ...]:
    """When each bar of the later years is (a day; a shorter or longer bar's start), the sealed
    year refused."""
    try:
        grid_search.refuse_sealed(bars)
    except ValueError as fault:
        raise ValueError(f"{name}: {fault}") from fault
    return tuple(
        bar.day if isinstance(bar, Bar) else bar.start
        for bar in bars
        if grid_search.day_of(bar) >= first
    )


def _gains(
    family: str, lines: Mapping[str, Sequence[Priced]], first: date
) -> dict[str, list[tuple[str, NDArray[np.float64] | None]]]:
    """Each line's later-day gains for each setting-and-stop key, None where it cannot be called."""
    settings = pooled_sets.chosen(family)
    engine = [handed(family, s) for s in settings]
    out: dict[str, list[tuple[str, NDArray[np.float64] | None]]] = {}
    for name, bars in lines.items():
        cut = sum(1 for bar in bars if grid_search.day_of(bar) < first)
        out[name] = []
        for setting, stops in zip(settings, cell.family(family, bars, engine), strict=True):
            for stop, decided in stops.items():
                key = f"{setting} {stop.value}"
                if isinstance(decided, str):
                    out[name].append((key, None))
                    continue
                trades = grid_search.trades_of(decided, [bar.open for bar in bars])
                out[name].append((key, grid_search.daily_gains(trades, bars)[cut:]))
    return out


def tries(family: str) -> int:
    """Every written setting times every stop."""
    return len(pooled_sets.chosen(family)) * len(STOP_BLOCKS)


def books(
    family: str, lines: Mapping[str, Sequence[Priced]], first: date
) -> dict[str, NDArray[np.float64]]:
    """A book for each setting and stop it could call: a row a line, the later days alone."""
    if not lines:
        raise ValueError("a pooled run needs at least one line")
    later = {name: _later(name, bars, first) for name, bars in lines.items()}
    usual = Counter(later.values()).most_common(1)[0][0]
    if not usual:
        raise ValueError(f"{', '.join(lines)}: no bars on or after {first} to score")
    for name, days in later.items():
        if days != usual:
            raise ValueError(f"{name}: its later days differ from the other lines'")
    gains = _gains(family, lines, first)
    keys = [key for key, _ in next(iter(gains.values()))]
    out: dict[str, NDArray[np.float64]] = {}
    for n, key in enumerate(keys):
        column = [rows[n][1] for rows in gains.values()]
        if not any(c is None for c in column):
            out[key] = np.vstack([c for c in column if c is not None])
    return out


def join(
    path: Path, listed: str, family: str, got: pooled_search.Pooled, frame: str = "daily"
) -> None:
    """Put each find on the ladder's waiting list, once, with its stop, list and tries."""
    written = {str(s): s for s in pooled_sets.chosen(family)}
    for key in got.finds:
        setting, stop = key.rsplit(" ", 1)
        found = grid_finds.Found(grid_finds.Kind.FIND, written[setting], f"pooled over {listed}")
        grid_queue.add(
            path,
            found,
            family=family,
            line=f"pooled {listed}",
            timeframe=frame,
            stop=stop,
            tries=got.tries,
        )


KEPT_FILE = "pooled_kept.json"


def _kept_key(listed: str, family: str, of: int) -> str:
    """The asking's names: list, family, written set and the tries it was marked by (`of`); never
    the first day."""
    return f"{listed} | {family} | {pooled_sets.chosen(family)} | {of} tries"


def _read_before(store: Mapping[str, str], listed: str, family: str, count: int) -> str | None:
    """The kept line of this asking marked by the most tries, none under `count`; a line kept with
    no count in its name was marked by the family's own."""
    own = tries(family)
    name = _kept_key(listed, family, own).removesuffix(f" | {own} tries")
    marked = {own: store[name]} if name in store else {}
    for key, said in store.items():
        head, _, tail = key.rpartition(" | ")
        if head == name:
            marked[int(tail.removesuffix(" tries"))] = said
    most = max(marked, default=0)
    return marked[most] if most >= count else None


def over(
    family: str,
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Priced]],
    first: date,
    joined: Callable[[str, pooled_search.Pooled], None] | None = None,
    keep: tuple[Path, str] | None = None,
    of: int | None = None,
) -> str:
    """Read each line's bars, leave out one whose later days are unlike the rest's, say it all.

    `of` is the tries the whole run marks every family by (none: this family's own).
    With `keep` (the file, the list's name) a family asked before, marked then by no fewer tries,
    says its kept line, marked "read before", and reads no price: the later years are read once."""
    count = tries(family) if of is None else of
    store: dict[str, str] = {}
    if keep is not None:
        if keep[0].exists():
            store = json.loads(keep[0].read_text(encoding="utf-8"))  # bounded: one line a family
        if (said := _read_before(store, keep[1], family, count)) is not None:
            return f"{said} (read before)"
    read = {line.symbol: bars_of(line) for line in lines}
    bare = [name for name, bars in read.items() if not bars]
    later = {name: _later(name, bars, first) for name, bars in read.items() if bars}
    usual = Counter(later.values()).most_common(1)[0][0] if later else ()
    kept = {name: read[name] for name, when in later.items() if when == usual}
    left = [name for name in later if name not in kept]
    got = run(family, kept, first, count)
    if joined is not None:
        joined(family, got)
    out = (
        f"{family}: pooled over {len(kept)} of {len(read)} lines, {got.tries} tries, "
        f"luck mark {got.mark:.2f}, {len(got.finds)} finds"
    )
    if left:
        out += f"; left out (later days unlike the others'): {', '.join(left)}"
    if bare:
        out += f"; left out (no bars of that frame): {', '.join(bare)}"
    if keep is not None:
        store[_kept_key(keep[1], family, count)] = out
        keep[0].write_text(json.dumps(store, indent=1), encoding="utf-8")
    return out


def every(
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Priced]],
    first: date,
    families: Sequence[str] = tuple(pooled_sets.POOLED_MARKS),
    joined: Callable[[str, pooled_search.Pooled], None] | None = None,
    keep: tuple[Path, str] | None = None,
) -> str:
    """Pool each written family the engine answers, name the rest, and total the tries."""
    for family in families:
        pooled_sets.chosen(family)
    answered = [family for family in families if family in cell.FAMILIES]
    total = sum(tries(family) for family in answered)  #: every family of the run marked by all
    rows = []
    for family in families:
        if family in cell.FAMILIES:
            rows.append(over(family, lines, bars_of, first, joined, keep, of=total))
        else:
            rows.append(f"{family}: not answered, the engine cannot yet run it, not run")
    rows.append(
        f"pooled {len(answered)} of {len(families)} written families over {len(lines)} lines, "
        f"{total} tries in all"
    )
    return "\n".join(rows)


def run(
    family: str, lines: Mapping[str, Sequence[Priced]], first: date, of: int | None = None
) -> pooled_search.Pooled:
    """Score every book against the luck mark the count of tries sets (`of`, none: this family's
    own); the tries told are all."""
    scored = books(family, lines, first)
    count = tries(family) if of is None else of
    mark = judge_tries.mark(count)
    days = {k: rows.mean(axis=0) for k, rows in scored.items()}
    finds = tuple(k for k, d in days.items() if d.std() > 0 and judge_luck.stand(d) >= mark)
    return pooled_search.Pooled(finds, count, mark)


def _framed(home: Path, frame: str) -> Callable[[Line], Sequence[Priced]]:
    """Each line's bars of the frame that ended before the sealed year; none held is no bars."""
    read = history_bars.reader(home, frame)
    last = SPANS[frame].seconds - 1

    def bars_of(line: Line) -> Sequence[Priced]:
        try:
            held = cast("Sequence[Timed]", read(line))
        except history_bars.NeverHeld:
            return ()
        ends = timedelta(seconds=last)
        return [bar for bar in held if (bar.start + ends).date() <= history_bars.SEALED_TO]

    return bars_of


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.pooled_run ema_cross funds 2018-01-02`: the family pooled over the held
    lines of the named list, the sealed last year shut, its one line told; each find joins the
    ladder's waiting list in the data folder. The list `every` takes each research list in turn,
    each told under its own name, a refused one with its reason. A frame of
    `LONGER_FRAMES` after the day searches its bars, readings kept and finds listed apart."""
    family, name, first, *more = argv
    if len(more) > 1 or (more and more[0] not in LONGER_FRAMES):
        raise ValueError(
            f"{' '.join(more)!r}: the frame is one of {', '.join(LONGER_FRAMES)}, or none"
        )
    every_one = family == "all"
    if name != "every" and name not in universe.LISTS:
        known = ", ".join(universe.LISTS)
        raise ValueError(f"{name!r} is no research list: one of {known}, or every")
    if not every_one:
        pooled_sets.chosen(family)
    home = Path(env["KESTREL2_DATA"])
    door = (
        _framed(home, more[0])
        if more
        else history_bars.Daily(history_bars.database(home), sealed=True)
    )
    start = date.fromisoformat(first)

    def one(listed: str) -> str:
        held = history_bars.lines(home, universe.LISTS[listed])
        frame = more[0] if more else "daily"
        joined = partial(join, home / grid_queue.WAITING_FILE, listed, frame=frame)
        kept = (home / KEPT_FILE, " ".join((listed, *more)))
        return (
            every(held, door, start, joined=joined, keep=kept)
            if every_one
            else over(family, held, door, start, joined, kept)
        )

    for listed in universe.LISTS if name == "every" else (name,):
        try:
            told = one(listed)
        except ValueError as fault:
            if name != "every":
                raise
            told = f"refused, {fault}"
        sys.stdout.write((f"{listed}: {told}" if name == "every" else told) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
