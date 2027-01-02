"""The hundred names to test with: the check of a name's daily bars and the seeded draw, on
tiny made-up bars (the operator's order of 27 December 2026)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from desk import venues
from desk.lines import Line
from desk.store import Bar
from lab import hundred

LINE = Line("MADE", "US", "USD", 1)
FIRST, DAY = date(2024, 1, 2), date(2024, 4, 1)


def _made() -> list[Bar]:
    """A clean quarter of New York sessions: a new price and a real volume each day."""
    days = venues.sessions("US", FIRST, date(2024, 3, 28))
    prices = [Decimal(100) + i % 7 for i in range(len(days))]
    return [Bar(d, p, p + 1, p - 1, p, 100_000) for d, p in zip(days, prices, strict=True)]


def _check(bars: list[Bar]) -> list[str]:
    return hundred.check(LINE, bars, DAY, since=FIRST, least=50)


def test_a_clean_name_passes_and_each_fault_is_named() -> None:
    made = _made()
    assert _check(made) == []
    assert "history" in _check(made[30:])[0]  # too short
    assert "missing" in " ".join(_check(made[:20] + made[28:]))  # eight sessions gone
    jump = {k: getattr(made[30], k) * 3 for k in ("open", "high", "low", "close")}
    assert _check([*made[:30], replace(made[30], **jump), *made[31:]])  # a wrong unit or print
    idle = [replace(b, volume=0) if i % 5 == 0 else b for i, b in enumerate(made)]
    assert "traded" in " ".join(_check(idle))
    assert "ends" in " ".join(_check(made[:-10]))


def test_the_draw_goes_round_every_name_before_one_repeats_and_is_repeatable() -> None:
    names = tuple(f"N{i}" for i in range(10))
    said: list[str] = []
    runs = [hundred.draw(7, run, 3, names=names, say=said.append) for run in range(10)]
    given = [name for run in runs for name in run.names]
    for at in range(0, 30, 10):
        assert sorted(given[at : at + 10]) == sorted(names)
    assert all(len(set(run.names)) == 3 for run in runs)
    assert hundred.draw(7, 4, 3, names=names, say=said.append) == runs[4]
    assert hundred.draw(8, 0, 10, names=names, say=said.append).names != tuple(given[:10])
    assert said[0] == str(runs[0])
    assert "seed=7 run=0" in said[0] and " ".join(runs[0].names) in said[0]
