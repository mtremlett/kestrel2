"""variants - A ROW'S SETTINGS TRIED, EACH ONE COUNTED: the variants of a spec row made from
the ranges of its settings, every one entered as a trial before it is run, and the centre of
a plateau reported, never a lone peak (canon B6).

A row's ranges (`Spec.ranges`, written in the catalogue and held to each block's declaration
by `Spec.parse`) each name one setting (its place and parameter) and the values to try,
lowest first; places joined by "+" share one setting, moved together. The variants are every
combination of the ranges the row's order keeps, 3 values and 4 make 12, in the ranges' order, and
the range's order is the plateau grid's (`lab.plateau`).

A variant is its row with other settings, so the row's known answers, which hold only at
the row's own, are not asked of it. Its name carries its settings and so tells it apart as a
trial; `find` makes it again from that name alone, and `rule` a rule a cell can run.
`lab.trials.enter` counts them all under the question, a variant never run as much as one
that won, and the pick is `lab.plateau`'s, the deepest setting of the passing surface.
This module reads `lab.spec` alone, so the rule book can make a variant from its name
without a cycle back through the rungs (#1608).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from itertools import product
from types import MappingProxyType

from desk.strategy import Rule
from lab.spec import PLACES, Spec, made


@dataclass(frozen=True)
class Variant:
    """A row with other settings, and the settings that made it."""

    setting: tuple[
        int | Decimal, ...
    ]  #: one value for each range, in the ranges' order (a plateau's)
    spec: Spec  #: the row with these settings, named by them


def _variant(spec: Spec, setting: tuple[int | Decimal, ...]) -> Variant:
    """The row with one setting of its ranges, in their order, named by it."""
    params = {place: dict(spec.params[place]) for place in PLACES}
    for (places, param), value in zip(spec.ranges, setting, strict=True):
        for place in places.split("+"):  # a shared setting moves in every place it is
            params[place][param] = value
    label = ",".join(
        f"{place}.{param}={v}" for (place, param), v in zip(spec.ranges, setting, strict=True)
    )
    frozen = MappingProxyType({place: MappingProxyType(p) for place, p in params.items()})
    named = f"{spec.name}[{label}]"  # a variant is tried as written: no ranges of its own
    return Variant(setting, replace(spec, name=named, params=frozen, ranges={}, order=()))


def variants(spec: Spec) -> tuple[Variant, ...]:
    """Every combination of the row's ranges as a spec of its own; a row without is refused."""
    if not spec.ranges:
        raise ValueError(f"spec {spec.name}: no ranges, so no variants")
    return tuple(_variant(spec, s) for s in filter(spec.ordered, product(*spec.ranges.values())))


def family(book: Mapping[str, Spec]) -> tuple[Variant, ...]:
    """Every variant of every ranged row of the book, row by row in the book's order."""
    return tuple(made for spec in book.values() if spec.ranges for made in variants(spec))


def find(specs: Mapping[str, Spec], name: str) -> Spec:
    """The variant of that name made again from its row, so a cell named by it can be run; a
    name no row's ranges make is refused. Its settings are read from the name, so asking costs
    the same whatever the row's variant count (rungs-fast-peak-bounded: building all 1,000 of a
    row to find one raised a cell's peak twentyfold)."""
    base, _, label = name.rpartition("[")
    row, said = specs.get(base), label.removesuffix("]").split(",")
    if row and row.ranges and name.endswith("]") and len(said) == len(row.ranges):
        written = [
            {f"{places}.{param}={v}": v for v in values}.get(part)
            for ((places, param), values), part in zip(row.ranges.items(), said, strict=True)
        ]
        setting = tuple(v for v in written if v is not None)
        if len(setting) == len(said) and row.ordered(setting):
            return _variant(row, setting).spec
    raise ValueError(f"no variant is called {name!r}")


def rule(specs: Mapping[str, Spec], name: str) -> type[Rule]:
    """The variant of that name as a rule made with no arguments, as a cell makes one
    (`spec.made`: declaring the bar its row trades on)."""
    return made(find(specs, name))
