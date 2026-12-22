"""judge_job - THE LADDER JOB'S ONE PASS: THE DOOR FIRST, THEN THE BOARD JUDGES THE REAL BOOK."""

from collections.abc import Callable, Sequence
from datetime import date
from functools import cache, partial
from pathlib import Path

from desk.lines import Line
from desk.store import Bar
from lab import history_bars, judge_traded, rulebook
from lab import judge_board as jb
from lab.judge_kept import Store


def run(
    data: Path, judged: date, door: Callable[[], None], names: Sequence[str] | None = None
) -> tuple[str, ...]:
    """Ask the door's check; when it raises nothing is judged or kept. When it opens, the board's
    own command judges the real book first on the store's prices under `data`, keeping each cell
    and answer there; then each rule of the research catalogue is asked by name into the same
    place. Handed `names`, those alone are judged in that order, each with its figure on the
    traded lines, as `python -m lab.judge_board <name>` says it, in one start: each fund read from
    the store once and the pound table made once, whatever the names. A rule the board refuses is
    one line naming it and why; any other fault stays loud. The last year is sealed: this job
    never reads it."""
    door()
    bars, store = _once(history_bars.reader(data, sealed=True)), Store(data / "judge_kept")
    if names is None:
        rows = jb.command(bars, judged, store=store, keep=data)
        return rows + _each(sorted(rulebook.specs()), bars, judged, store, data, lambda _n, r: r)
    pounds = cache(partial(history_bars.pounds, data))
    traded = partial(judge_traded.beside, door=bars, pounds=pounds)
    return _each(names, bars, judged, store, data, partial(jb.beside_traded, beside=traded))


def _each(
    names: Sequence[str],
    bars: Callable[[Line], Sequence[Bar]],
    judged: date,
    store: Store,
    data: Path,
    traded: Callable[[str, tuple[str, ...]], tuple[str, ...]],
) -> tuple[str, ...]:
    """Each name's rows in turn, a name the board refuses one row naming it and why."""
    rows: tuple[str, ...] = ()
    for name in names:
        try:
            got = jb.command(bars, judged, store=store, keep=data, only=name)
        except jb.Refused as why:
            rows += (f"{name}: refused, {why}",)
            continue
        rows += traded(name, got)
    return rows


def _once(door: Callable[[Line], Sequence[Bar]]) -> Callable[[Line], Sequence[Bar]]:
    """The store's door, each line read from it once in this start and served again as read; a
    line the door refuses is refused again when asked again, never kept as an answer."""
    kept: dict[Line, tuple[Bar, ...]] = {}

    def read(line: Line) -> Sequence[Bar]:
        if line not in kept:
            kept[line] = tuple(door(line))
        return kept[line]

    return read
