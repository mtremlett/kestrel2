"""card_missing - WHICH PART THE ENGINE LACKS FOR THE MOST DRAFTED CARDS.

`python -m lab.card_missing <folder>` reads each drafted row as `lab.card_rows` does and says how
many it can run; for the rest, each missing part and how many rows need it, the commonest first. A
name no closed list holds is a missing part; a row with none but still refused is counted by the
engine's own words. It writes no file."""

from __future__ import annotations

import sys
import tomllib
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from lab import card_rows

ANY_PART = (
    card_rows.ROW_NEEDS
    | card_rows.ROW_MAY
    | card_rows.RULE_PARTS
    | card_rows.SIGNAL_PARTS
    | card_rows.PAIR_PARTS
)  #: every name some kind of row may hold


def lacks(path: Path) -> list[str]:
    """What keeps one drafted row from running; nothing where the engine takes it."""
    try:
        raw = tomllib.loads(path.read_text("utf-8"))  # bounded: one row
        if unknown := raw.keys() - ANY_PART:
            return sorted(unknown)
        card_rows.Row.parse(path.stem, raw)
    except ValueError as why:
        return [str(why).removeprefix(f"{path.stem}: ")]
    return []


def main(argv: Sequence[str] | None = None) -> int:
    """Print the count for a folder; 1 where it holds no row, so nothing could be told."""
    folder = Path((sys.argv[1:] if argv is None else argv)[0])
    found = [lacks(path) for path in sorted(folder.glob("*.toml"))]
    if not found:
        sys.stdout.write(f"no drafted row (*.toml) in {folder}: nothing counted\n")
        return 1
    sys.stdout.write(f"the engine can run {found.count([])} of {len(found)} drafted rows\n")
    counts = Counter(part for parts in found for part in parts)
    for part, n in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        sys.stdout.write(f"{n} rows need: {part}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
