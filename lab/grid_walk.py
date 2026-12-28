"""His lines walked through the hourly pairs and the combinations, a count a call (RB-830)."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from lab import grid_combo_search, grid_mtf_search, grind, universe


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grid_walk 5`: the next 5 lines undone, each through both searches once."""
    (given,) = argv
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
        for search in (grid_mtf_search, grid_combo_search):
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
