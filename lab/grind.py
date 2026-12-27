"""grind - WALKS HIS LINES FIRST, THEN THE RESEARCH LIST, CARRIES ON, AND SAYS ITS DAY.

RB-829. The one search command (`grid_search.search`) runs one family on one line; this walks the
lines in his order (`universe.WATCHLIST`, then the list's others, no line twice), each line kept
in its own file, and called again carries on from the first setting not yet tried. It reads no
model and spends no token. Each call ends with one line: the family, the lines done of those
asked, the settings tried, the settings left and the hours left at the speed it just ran, and
each line passed over because it has no prices before the sealed year (RB-946)."""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from desk.lines import Line
from desk.store import Bar
from lab import grid_search, history_bars, ticker_page, universe
from lab.presets import STOP_BLOCKS


def order(among: Sequence[Line]) -> tuple[Line, ...]:
    """His held lines in his order, then the lines of `among` he did not hold; no line twice."""
    return (*universe.WATCHLIST, *(ln for ln in among if ln not in universe.WATCHLIST))


def run(
    family: str,
    settings: Sequence[tuple[int, ...]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Bar]],
    folder: Path,
    most: int,
) -> str:
    """Search line after line, `most` settings at the most this call, and say the day in a line."""
    return _day(family, settings, lines, bars_of, folder, most)[2]


def walk(
    ranges: Mapping[str, Sequence[tuple[int, ...]]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Bar]],
    folder: Path,
    most: int,
    wide: int = 0,
) -> str:
    """Walk each family in the order given over every line, sharing `most`; one day line each.

    RB-962 (1): with `wide` above 0, every line first gets `wide` settings spread from the first
    to the last of each family's range, and only then the rest, line after line."""
    said: list[str] = []
    if wide > 0:
        reached = len(lines)
        for family, settings in ranges.items():
            spent, done, _ = _day(family, _spread(settings, wide), lines, bars_of, folder, most)
            reached = min(reached, done)
            most -= spent
        said.append(f"wide pass: {len(ranges)} families, {reached} of {len(lines)} lines")
    for family, settings in ranges.items():
        spent, _, text = _day(family, settings, lines, bars_of, folder, most, wide)
        said.append(text)
        most -= spent
    said.append(_all_told(ranges, lines, bars_of, folder))
    return "\n".join(said)


def _all_told(
    ranges: Mapping[str, Sequence[tuple[int, ...]]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Bar]],
    folder: Path,
) -> str:
    """RB-962 (3): every try the files hold, each setting under each stop, counted once."""
    tries = 0
    for family in ranges:
        for line in lines:
            file = folder / f"{family}-{line.venue}-{line.symbol}.jsonl"
            if file.is_file() and (bars := bars_of(line)):
                tries += grid_search.search(family, bars, (), file, 0).tried
    return (
        f"all told: {tries} tries over {len(ranges)} families and {len(lines)} lines, "
        "each stop counted"
    )


def _spread(settings: Sequence[tuple[int, ...]], count: int) -> Sequence[tuple[int, ...]]:
    """`count` settings spaced across the range, its first and its last among them."""
    if count >= len(settings):
        return settings
    if count == 1:
        return settings[:1]
    last = len(settings) - 1
    return tuple(settings[round(i * last / (count - 1))] for i in range(count))


def close(
    settings: Sequence[tuple[int, ...]], count: int, rows: Sequence[grid_search.Row]
) -> tuple[tuple[int, ...], ...]:
    """The closer look after a spaced one of `count`: the unlooked settings lying between two
    neighbouring spaced settings that both earned above nothing after costs under some stop."""
    spaced = _spread(settings, count)
    earned = {r.setting for r in rows if r.yearly is not None and r.yearly > 0}
    at = {s: i for i, s in enumerate(settings)}
    chosen: set[tuple[int, ...]] = set()
    for low, high in zip(spaced, spaced[1:], strict=False):
        if low in earned and high in earned:
            chosen.update(settings[at[low] + 1 : at[high]])
    return tuple(s for s in settings if s in chosen)


def _todo(
    settings: Sequence[tuple[int, ...]], wide: int, file: Path, family: str, bars: Sequence[Bar]
) -> Sequence[tuple[int, ...]]:
    """What a line looks at: all of `settings`, or the spaced ones and the close ones."""
    if wide <= 0:
        return settings
    rows = grid_search.search(family, bars, (), file, 0).rows if file.is_file() else ()
    return (*_spread(settings, wide), *close(settings, wide, rows))


def _day(
    family: str,
    settings: Sequence[tuple[int, ...]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Bar]],
    folder: Path,
    most: int,
    close_of: int = 0,
) -> tuple[int, int, str]:
    """(settings tried now, lines done, the day line) of one family."""
    tried_now, tried, done, total, sampled = 0, 0, 0, 0, 0
    passed: list[str] = []
    started = time.monotonic()
    for line in lines:
        file = folder / f"{family}-{line.venue}-{line.symbol}.jsonl"
        if most - tried_now <= 0 and not file.is_file():
            total += len(settings)
            continue
        bars = bars_of(line)
        if not bars:
            passed.append(f"; passed over {line.symbol}: no prices before the seal")
            continue
        todo = _todo(settings, close_of, file, family, bars)
        before = _kept(file, tried_now, most, family, line, todo, bars)
        tried_now += before[0]
        tried += before[1]
        total += len(settings)
        full = before[1] == len(settings)
        done += full
        sampled += before[1] == len(todo) and not full
    left = total - tried
    kept = f"; {sampled} lines sampled, never called full" if sampled else ""
    seconds = max(time.monotonic() - started, 1e-9)
    hours = f"{left * seconds / tried_now / 3600:.1f}" if tried_now else "not known"
    return (
        tried_now,
        done,
        (
            f"{family}: {done} of {len(lines)} lines done, {tried} settings tried, {left} left, "
            f"{hours} hours left at this speed{kept}{''.join(passed)}"
        ),
    )


def _kept(
    file: Path,
    spent: int,
    most: int,
    family: str,
    line: Line,
    settings: Sequence[tuple[int, ...]],
    bars: Sequence[Bar],
) -> tuple[int, int]:
    """(settings tried by this call, settings the file holds) for one line."""
    held = _held(file, family, bars)
    room = max(most - spent, 0)
    found = grid_search.search(family, bars, settings, file, room)
    words = ticker_page.page(family, line.symbol, ticker_page.best(found, bars, 3))
    file.with_suffix(".txt").write_text(words + "\n", encoding="utf-8")
    kept = found.tried // len(STOP_BLOCKS)
    return kept - held, kept


def _held(file: Path, family: str, bars: Sequence[Bar]) -> int:
    """How many settings the line's file holds before this call: none where it has no file."""
    if not file.is_file():
        return 0
    return grid_search.search(family, bars, (), file, 0).tried // len(STOP_BLOCKS)


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grind 500 [family ...]`: whole ranges, 500 settings this call in all."""
    most, named = int(argv[0]), argv[1:]
    home = Path(env["KESTREL2_DATA"])
    daily = history_bars.Daily(history_bars.database(home), sealed=True)
    folder = home / "grind"
    folder.mkdir(exist_ok=True)
    lines = order(universe.UNIVERSE)
    ranges = {f: grid_search.WHOLE_RANGES[f] for f in named or grid_search.WHOLE_RANGES}
    sys.stdout.write(walk(ranges, lines, daily, folder, most, wide=3) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
