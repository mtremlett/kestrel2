"""The cost table set against the paper fills each month (NORTH_STAR M4, RB-1013)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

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


def test_fills_far_cheaper_than_the_table_are_a_drift_too_never_within(tmp_path: Path) -> None:
    """M4 allows a drift of a fifth either way: a table that charges twice what the fills cost is
    as wrong as one that charges half, and kills strategies that would have earned."""
    from lab import cost_drift

    path = tmp_path / "desk" / "fill_costs.jsonl"
    pot = tmp_path / "desk" / "fill_costs_pot.json"
    cases = (
        ("0.05", "under", "cost drift 2026-12: under, 30 fills, 50% cheaper"),
        ("0.079", "under", "cost drift 2026-12: under, 30 fills, 21% cheaper"),
        ("0.08", "within", "cost drift 2026-12: within, 30 fills, 20% cheaper"),
        ("0.12", "within", "cost drift 2026-12: within, 30 fills, 20% dearer"),
        ("0.13", "over", "cost drift 2026-12: over, 30 fills, 30% dearer"),
    )
    for measured, verdict, words in cases:
        cost = Decimal(measured)
        got = slippage.Verdict(30, "within", cost, Decimal("0.10"), date(2026, 12, 24))
        slippage.keep(path, {}, got)
        read = cost_drift.drift(pot)
        assert (read.verdict, cost_drift.say(read)) == (verdict, words), measured


def test_one_command_measures_the_nights_fills_then_says_the_months_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command keeps the night's pot record itself, then says its month, fills and drift."""
    from datetime import UTC, datetime

    from desk import book, order_times
    from desk.broker import Fill
    from desk.lines import LINES
    from lab import cost_drift

    day, at = date(2026, 11, 10), datetime(2026, 11, 10, 14, 30, tzinfo=UTC)

    def said(fills: int, price: str) -> str:
        """The command's last line, of this many buys at this price in a market at 100."""
        made = [
            Fill(str(n), f"o-rsi2-{n}", LINES[0].symbol, 10, Decimal(price), day)
            for n in range(fills)
        ]
        monkeypatch.setattr(book, "fills", lambda _root: made)
        monkeypatch.setattr(
            order_times, "first_fills", lambda _root: {f.order_id: at for f in made}
        )
        monkeypatch.setattr(slippage, "stored", lambda _home: lambda _line, _at: Decimal(100))
        assert cost_drift.main({"KESTREL2_DATA": str(tmp_path)}) == 0
        return capsys.readouterr().out.strip().splitlines()[-1]

    dear = said(30, "101")
    assert dear.startswith("cost drift 2026-11: over, 30 fills, ") and dear.endswith("% dearer")
    assert said(30, "100").startswith("cost drift 2026-11: under, 30 fills, ")
    assert said(2, "101") == "cost drift 2026-11: too few, 2 fills"
    assert said(0, "101") == "cost drift: too few, 0 fills"
