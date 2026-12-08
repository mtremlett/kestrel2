"""ladder_epon - THE EPONYMOUS RULES THE LADDER LISTS: every rule of every `desk/eponymous_*.py`,
then any the catalogue's specs add, each listed once; a rule that takes data, a QUARRY row, or a
row reading bars other than its line's own (B3: the cell serves those alone), is left out.
Split out of `lab/ladder.py` (O79), whose sets judge them; it never imports the ladder."""

from __future__ import annotations

import importlib
import inspect
from pathlib import Path

import desk
from desk.strategy import Rule
from lab import rulebook
from lab.spec import Reads, Spec

DESK = Path(desk.__file__).parent  #: the one list of eponymous files: this folder
#: The one mark of a QUARRY row (B6): its source starts so. The old desk's families, entered as
#: rows with cases worked by hand; set EPON is the published rules alone, so it never lists them.
QUARRY = "QUARRY:"


def eponymous(folder: Path = DESK, book: Path | None = None) -> tuple[str, ...]:
    """Every rule of every `desk/eponymous_*.py`, then any the catalogue's specs add; a file with no
    `EPONYMOUS` is refused. A rule that takes data (Zweig's breadth), a QUARRY row, or a row reading
    ratio or breadth bars (Mansfield's) is left out: the cell would feed it share prices.
    A name in both is one rule, listed once: the specs are read beside the Python rules, so none
    goes unregistered when the Python ones go."""
    for path in sorted(folder.glob("eponymous_*.py")):
        module = importlib.import_module(f"{desk.__name__}.{path.stem}")
        if not hasattr(module, "EPONYMOUS"):
            raise ValueError(f"{module.__name__} names its rules in no EPONYMOUS mapping")
    every, specs = rulebook.eponymous(folder), rulebook.specs(book, folder)
    python = tuple(n for n, make in every.items() if not _needs_data(make) and _own(specs.get(n)))
    return python + tuple(
        n
        for n, spec in specs.items()
        if n not in python
        and _own(spec)
        and not spec.source.startswith(QUARRY)
        and not _needs_data(every.get(n) or rulebook._made(spec))
    )


def _own(spec: Spec | None) -> bool:
    """Whether the rule decides on its line's own prices: no catalogue row, or one that reads so."""
    return spec is None or spec.reads is Reads.OWN


def _needs_data(make: type[Rule]) -> bool:
    """Whether the rule cannot be made without an argument."""
    return any(p.default is p.empty for p in inspect.signature(make).parameters.values())
