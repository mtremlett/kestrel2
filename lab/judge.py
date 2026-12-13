"""judge - the new ladder's own command, `python -m lab.judge <folder of real prices>` (LAD-01).

Its WORLD_TABLE has a row a planted world (`lab.worlds.PLANTS`) and a column a rung: the share of seeds
the rung passes, and how many worlds it was counted over, fixed before the rung is written and
never after its result is seen. While one cell is empty or wrong no set of real prices is read.
Nothing here runs through the old ladder.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from lab.worlds import PLANTS, Plant

COLUMNS_OF_RUNGS = ("costs", "luck", "years", "walk_forward", "market", "survival")  #: each one a column
FALSE_PASS = 0.05  #: the most a rung may pass of a world with no edge that can be had today


@dataclass(frozen=True)
class Rate:
    """A cell: the share of a world's seeds a rung passes and the count of worlds it stands on."""

    rate: float
    worlds: int

    def __post_init__(self) -> None:
        """Refuse a share outside 0 to 1 or a count of no worlds."""
        if not 0 <= self.rate <= 1 or self.worlds < 1:
            raise ValueError(f"a cell of rate {self.rate} over {self.worlds} worlds is no cell")


Table = Mapping[str, Mapping[str, Rate | None]]
WORLD_TABLE: Table = {rung: {plant.name: None for plant in PLANTS} for rung in COLUMNS_OF_RUNGS}


def _wrong(plant: Plant, cell: Rate) -> bool:
    """True where a world no edge can be had in is said to be passed more than `FALSE_PASS`."""
    return not plant.passes and cell.rate > FALSE_PASS


def refusals(table: Table, plants: Sequence[Plant] = PLANTS) -> list[str]:
    """A line a column that has an empty or a wrong cell, naming the worlds."""
    out = []
    for rung, column in table.items():
        empty = [p.name for p in plants if column.get(p.name) is None]
        wrong = [p.name for p in plants if (c := column.get(p.name)) and _wrong(p, c)]
        out += [f"{rung}: no rate yet for {', '.join(empty)}"] * bool(empty)
        out += [f"{rung}: a rate over {FALSE_PASS:.0%} for {', '.join(wrong)}"] * bool(wrong)
    return out


def main(argv: Sequence[str], table: Table = WORLD_TABLE) -> int:
    """Judge the set of prices in the folder named, or refuse it, naming each column. Exit 2 is a
    refusal; no price is read before the table is whole."""
    if len(argv) != 1:
        sys.stdout.write("usage: python -m lab.judge <folder of real prices>
")
        return 1
    if found := refusals(table):
        sys.stdout.write("REFUSED: the planted worlds have no right answer yet:
")
        sys.stdout.write("
".join(found) + "
")
        return 2
    raise NotImplementedError("rung by rung: no rung is written yet, so none judges a set")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
