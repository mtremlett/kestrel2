"""His lines walked through the hourly pairs, the combinations and the opening range (RB-830)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from lab import (
    grid_combo_search,
    grid_mtf_search,
    grid_orb_search,
    grind,
    history_bars,
    universe,
)


def told(folder: Path) -> str:
    """Every line's kept combinations: a head of totals, then each set of families kept, the one
    on the most lines first. It reads the kept files alone, a time frame's
    counted apart: it is no further line."""
    held: dict[str, list[str]] = {}
    searched = keeping = tried = framed = early = 0
    for file in sorted(folder.glob("combinations-*.json")):
        if file.stem.rsplit("-", 1)[-1] in history_bars.READS:
            framed += 1
            continue
        found = json.loads(file.read_text("utf-8"))  # bounded: one line's kept sets
        searched += 1
        keeping += bool(found["kept"])
        tried += found["tried"]
        early += found.get("gains") != grid_combo_search.AFTER_COSTS
        for families in found["kept"]:
            name = " + ".join(sorted(families))
            held.setdefault(name, []).append(file.stem.removeprefix("combinations-"))
    costs = f"{early} of them judged before costs" if early else "gains are after costs"
    said = [
        f"{searched} lines searched, {keeping} kept a combination, {tried} combinations tried;"
        f" {costs}, nothing judged"
    ]
    if framed:
        many = "search" if framed == 1 else "searches"
        said.append(f"{framed} time-frame {many} not counted here")
    for name, lines in sorted(held.items(), key=lambda each: (-len(each[1]), each[0])):
        many = "line" if len(lines) == 1 else "lines"
        said.append(f"{name}: {len(lines)} {many}: {', '.join(lines)}")
    return "".join(f"{each}\n" for each in said)


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_walk 5`: the next 5 lines undone, each through all three searches once.
    `python -m lab.grid_walk told`: what the combinations searched so far kept."""
    (given,) = argv
    if given == "told":
        sys.stdout.write(told(Path(env["KESTREL2_DATA"]) / "grid_search"))
        return 0
    count = int(given)
    if count < 1:
        raise ValueError(f"{count} lines: a walk takes at least 1")
    home = Path(env["KESTREL2_DATA"])
    file = home / "grid_search" / "walk-done.json"
    done: list[str] = []
    if file.exists():
        done = json.loads(file.read_text("utf-8"))  # bounded: 3,614 symbols
    lines = [line.symbol for line in grind.order(universe.UNIVERSE)]
    for symbol in [each for each in lines if each not in done][:count]:
        for search in (grid_mtf_search, grid_combo_search, grid_orb_search):
            try:
                search.main([symbol], env)
            except ValueError as refused:
                sys.stdout.write(f"{refused}\n")
        done.append(symbol)
        file.parent.mkdir(exist_ok=True)
        file.write_text(json.dumps(done), encoding="utf-8")
    sys.stdout.write(f"{len(done)} of {len(lines)} lines done\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
