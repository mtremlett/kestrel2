"""The cost table set against the paper fills each month (NORTH_STAR M4, RB-1013)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from lab import slippage


def test_fills_thirty_per_cent_dearer_than_the_table_read_as_over_and_too_few_is_never_within(
    tmp_path: Path,
) -> None:
    """A pot of 30 fills 30% dearer than the table is over; 10% is within; 3 fills is too few."""
    from lab import cost_drift

    path = tmp_path / "desk" / "fill_costs.jsonl"
    pot = tmp_path / "desk" / "fill_costs_pot.json"
    cases = (
        (30, Decimal("0.13"), "over", Decimal("0.30")),
        (30, Decimal("0.11"), "within", Decimal("0.10")),
    )
    for fills, measured, verdict, drift in cases:
        got = slippage.Verdict(fills, "within", measured, Decimal("0.10"), date(2026, 12, 24))
        slippage.keep(path, {}, got)
        before = pot.read_bytes()
        read = cost_drift.drift(pot)
        assert (read.month, read.fills, read.verdict) == ("2026-12", fills, verdict)
        assert read.drift == drift
        assert pot.read_bytes() == before
    few = slippage.Verdict(3, "unjudged", None, None, date(2026, 12, 24))
    slippage.keep(path, {}, few)
    read = cost_drift.drift(pot)
    assert (read.month, read.fills, read.verdict, read.drift) == ("2026-12", 3, "too few", None)
