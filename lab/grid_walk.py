"""His lines walked through the hourly pairs, the combinations and the opening range (RB-830)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType

from desk import bars
from lab import (
    grid_combo_search,
    grid_mtf_search,
    grid_orb_search,
    grind,
    history_bars,
    universe,
)


def _kept(files: Sequence[Path], frame: str) -> list[str]:
    """A head of totals for one time frame's files, then each set of families kept, the one on
    the most lines first."""
    held: dict[str, list[str]] = {}
    keeping = tried = early = 0
    for file in files:
        found = json.loads(file.read_text("utf-8"))  # bounded: one line's kept sets
        keeping += bool(found["kept"])
        tried += found["tried"]
        early += found.get("gains") != grid_combo_search.AFTER_COSTS
        for families in found["kept"]:
            name = " + ".join(sorted(families))
            held.setdefault(name, []).append(
                file.stem.removeprefix("combinations-").removesuffix(f"-{frame}")
            )
    costs = f"{early} of them judged before costs" if early else "gains are after costs"
    said = [
        f"{len(files)} lines searched, {keeping} kept a combination, {tried} combinations tried;"
        f" {costs}, nothing judged"
    ]
    for name, lines in sorted(held.items(), key=lambda each: (-len(each[1]), each[0])):
        many = "line" if len(lines) == 1 else "lines"
        said.append(f"{name}: {len(lines)} {many}: {', '.join(lines)}")
    return said


def told(folder: Path) -> str:
    """Every line's kept combinations on the days, then each time frame's under its own name. It
    reads the kept files alone."""
    files: dict[str, list[Path]] = {frame: [] for frame in ("", *history_bars.READS)}
    for file in sorted(folder.glob("combinations-*.json")):
        frame = next((f for f in history_bars.READS if file.stem.endswith(f"-{f}")), "")
        files[frame].append(file)
    said: list[str] = []
    for frame, of_frame in files.items():
        if frame and not of_frame:
            continue
        mark = f"{frame}: " if frame else ""
        said += [mark + each for each in _kept(of_frame, frame)]
    return "".join(f"{each}\n" for each in said)


def _done(file: Path) -> list[str]:
    """The symbols a walk has finished, as kept in `file`."""
    if not file.exists():
        return []
    done: list[str] = json.loads(file.read_text("utf-8"))  # bounded: 3,614 symbols
    return done


def _search(
    search: ModuleType, argv: Sequence[str], env: Mapping[str, str], mark: str = ""
) -> None:
    """One search; a refusal is said, after `mark`, and the walk goes on."""
    try:
        search.main(argv, env)
    except ValueError as refused:
        sys.stdout.write(f"{mark}{refused}\n")


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_walk 5`: the next 5 lines undone, each through all three searches once,
    and its combinations on each other time frame once.
    `python -m lab.grid_walk told`: what the combinations searched so far kept."""
    (given,) = argv
    if given == "told":
        sys.stdout.write(told(Path(env["KESTREL2_DATA"]) / "grid_search"))
        return 0
    count = int(given)
    if count < 1:
        raise ValueError(f"{count} lines: a walk takes at least 1")
    folder = Path(env["KESTREL2_DATA"]) / "grid_search"
    days_file, frames_file = folder / "walk-done.json", folder / "walk-frames-done.json"
    done, framed = _done(days_file), _done(frames_file)
    lines = [line.symbol for line in grind.order(universe.UNIVERSE)]
    frames = [frame for frame in grind.FRAMES if frame != bars.DAILY]
    for symbol in [each for each in lines if each not in done or each not in framed][:count]:
        if symbol not in done:
            for search in (grid_mtf_search, grid_combo_search, grid_orb_search):
                _search(search, [symbol], env)
            done.append(symbol)
            folder.mkdir(exist_ok=True)
            days_file.write_text(json.dumps(done), encoding="utf-8")
        for frame in frames:
            _search(grid_combo_search, [symbol, frame], env, f"{symbol} {frame}: ")
        framed.append(symbol)
        frames_file.write_text(json.dumps(framed), encoding="utf-8")
    sys.stdout.write(f"{len(framed)} of {len(lines)} lines done\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
