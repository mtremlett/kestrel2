"""A Trading 212 holding's plan carries only what the watch reads (Part of RB-1208)."""

from dataclasses import fields
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import t212_track
from desk.lines import Line
from desk.store import Bar

D = Decimal
LINE = Line("TST", "LSE", "GBP", 1, isin="GB00BH4HKS39")


def _bar(day: date, high: str, low: str) -> Bar:
    return Bar(day, D(100), D(high), D(low), D(100), 1000)


def test_a_holdings_plan_carries_only_what_the_watch_reads() -> None:
    first = date(2026, 10, 1)
    seen = [_bar(first + timedelta(i), "100", "92" if i == 39 else "96") for i in range(40)]
    bought = seen[-1].day
    held = t212_track.Holding("GB00BH4HKS39", "TST", D(200), D(100), bought, "GBP")
    #: R is 8, so the take-profits stand at 108, 116 and 124.
    for high, reached, lift in (("101", 0, 92), ("111", 1, 100), ("121", 2, 108), ("125", 3, 116)):
        made = t212_track.plan(LINE, held, [*seen, _bar(bought + timedelta(1), high, "99")])
        assert (made.r, made.tps) == (D(8), (D(108), D(116), D(124)))
        assert (made.reached, made.swing, made.lift(reached)) == (reached, D(92), D(lift))
        assert len(made.hits) == reached
    kept = {"holding", "last", "r", "tps", "reached", "swing", "hits"}
    assert {part.name for part in fields(t212_track.Plan)} == kept
    assert not hasattr(t212_track, "MANUAL_RISK")
    code = Path(t212_track.__file__).read_text(encoding="utf-8")
    assert len(code.splitlines()) <= 158
