"""simcity_incidents: a night's drill that stands something in for the desk's own does it one
way, `patch`, which puts the desk's own back however the drill ends; each still judges."""

from __future__ import annotations

import ast
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from desk import book, book_parts, listing, paper, placing_parts, running
from desk import simcity_incidents as city

DAY = date(2026, 12, 9)  #: a Wednesday both markets keep
SWAPPED = (
    (book, "positions"),
    (book_parts, "RATES"),
    (book_parts, "_BY_CURRENCY"),
    (listing, "read"),
    (paper, "dial"),
    (paper, "read"),
    (paper, "socket"),
    (placing_parts, "cancel"),
    (running, "step"),
)
DRILLS = (
    (city.SLOW_STEP, city.slow_step),
    (city.ONE_READ, city.one_read),
    (city.ID_FREED, city.client_id_kept),
    (city.REFUSED_CANCEL, city.refused_cancel),
    (city.SIZED_STOP, city.sized_stop),
)


def test_the_drills_stand_in_for_the_desk_one_way_and_leave_it_as_it_was(tmp_path: Path) -> None:
    """Five drills lived on a bare world: each promise holds and the desk's own is back after
    each; no drill swaps a name by hand, and the file is at least fifteen lines shorter."""
    kept, lived = dict[str, bool](), list[date]()
    life = SimpleNamespace(
        desk=tmp_path,
        promise=kept.__setitem__,
        live=lived.append,
        pretend=SimpleNamespace(submitted=tuple),
    )
    own = [vars(module)[name] for module, name in SWAPPED]
    for words, drill in DRILLS:
        drill(life, DAY)  # type: ignore[arg-type]
        now = [vars(module)[name] for module, name in SWAPPED]
        assert all(a is b for a, b in zip(now, own, strict=True)), f"not put back: {words}"
    assert kept == {words: True for words, _ in DRILLS} and lived == [DAY] * len(DRILLS)
    source = Path(city.__file__).read_text(encoding="utf-8")
    by_hand = [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Subscript)
        and isinstance(node.ctx, ast.Store)
        and ast.unparse(node.value).startswith("vars(")
    ]
    assert by_hand == [], f"swapped by hand at lines {by_hand}"
    assert len(source.splitlines()) <= 805, "the copies are still here: 820 lines before"
