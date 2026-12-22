"""judge_job - THE LADDER JOB'S ONE PASS: THE DOOR FIRST, THEN THE BOARD JUDGES THE REAL BOOK."""

from collections.abc import Callable, Sequence
from datetime import date
from functools import cache, partial
from pathlib import Path

from desk.lines import Line
from desk.store import Bar
from lab import card_board, history_bars, judge_traded, rulebook
from lab import judge_board as jb
from lab.judge_kept import Store


def run(
    data: Path,
    judged: date,
    door: Callable[[], None],
    names: Sequence[str] | None = None,
    gate: Callable[[str], str | None] = card_board.gate,
) -> tuple[str, ...]:
    """Ask the door's check; when it raises nothing is judged or kept. When it opens, the board's
    own command judges the real book first on the store's prices under `data`, keeping each cell
    and answer there; then each rule of the research catalogue is asked by name into the same
    place. Handed `names`, those alone are judged in that order, each with its figure on the
    traded lines, as `python -m lab.judge_board <name>` says it, in one start: each fund read from
    the store once and the pound table made once, whatever the names. No name enters a set unless
    `gate` lets it: it has a faithful card's row, confirmed and frozen; the refused are said first,
    each with what is missing. A rule the board refuses is one line naming it and why; any other
    fault stays loud. The last year is sealed: this job never reads it."""
    door()
    bars, store = Once(history_bars.reader(data, sealed=True)), Store(data / "judge_kept")
    if names is None:
        rows = jb.command(bars, judged, store=store, keep=data)
        return rows + _each(sorted(rulebook.specs()), bars, judged, store, data, lambda _n, r: r)
    pounds = cache(partial(history_bars.pounds, data))
    traded = partial(judge_traded.beside, door=bars, pounds=pounds)
    shut = {name: why for name in names if (why := gate(name))}
    beside = partial(jb.beside_traded, beside=traded)
    open_ = [name for name in names if name not in shut]
    refused = tuple(f"{name}: {why}" for name, why in shut.items())
    return refused + _each(open_, bars, judged, store, data, beside)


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


class Once:
    """The store's door, each line read from it once in this start and served again as read, with
    its dividends or as `traded`; a line the door refuses is refused again when asked again, never
    kept as an answer."""

    def __init__(self, door: Callable[[Line], Sequence[Bar]]) -> None:
        self._door = door
        self._kept: dict[tuple[Line, bool], tuple[Bar, ...]] = {}

    def __call__(self, line: Line) -> Sequence[Bar]:
        if (line, False) not in self._kept:
            self._kept[line, False] = tuple(self._door(line))
        return self._kept[line, False]

    def traded(self, line: Line) -> Sequence[Bar]:
        """The line's bars as traded, dividends never added back."""
        if (line, True) not in self._kept:
            if (door := getattr(self._door, "traded", None)) is None:
                raise ValueError("the store's door serves no prices as traded")
            self._kept[line, True] = tuple(door(line))
        return self._kept[line, True]
