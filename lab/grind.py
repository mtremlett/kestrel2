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
    tried_now, tried, done = 0, 0, 0
    passed: list[str] = []
    started = time.monotonic()
    for line in lines:
        file = folder / f"{family}-{line.venue}-{line.symbol}.jsonl"
        if most - tried_now <= 0 and not file.is_file():
            continue
        bars = bars_of(line)
        if not bars:
            passed.append(f"; passed over {line.symbol}: no prices before the seal")
            continue
        before = _kept(file, tried_now, most, family, line, settings, bars)
        tried_now += before[0]
        tried += before[1]
        done += before[1] == len(settings)
    left = (len(lines) - len(passed)) * len(settings) - tried
    seconds = max(time.monotonic() - started, 1e-9)
    hours = f"{left * seconds / tried_now / 3600:.1f}" if tried_now else "not known"
    return (
        f"{family}: {done} of {len(lines)} lines done, {tried} settings tried, {left} left, "
        f"{hours} hours left at this speed{''.join(passed)}"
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
    """`python -m lab.grind ema_cross 500`: the family's whole range, 500 settings this call."""
    family, most = argv[0], int(argv[1])
    home = Path(env["KESTREL2_DATA"])
    daily = history_bars.Daily(history_bars.database(home), sealed=True)
    folder = home / "grind"
    folder.mkdir(exist_ok=True)
    lines = order(universe.UNIVERSE)
    sys.stdout.write(
        run(family, grid_search.WHOLE_RANGES[family], lines, daily, folder, most) + "\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
