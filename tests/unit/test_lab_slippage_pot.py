"""The whole pot's kept cost and earnings leave out the zoo, a machinery test (RB-794)."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, order_times
from desk.lines import LINES
from lab import slippage


def test_the_pots_cost_and_earnings_leave_out_the_machinery_tests_trades(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Four dear round trips of the desk's own are over the limit, whatever twenty cheap zoo ones
    cost; a judged strategy's paper ticket is the desk's own; each zoo rule keeps its own record."""
    line = next(x for x in LINES if x.currency == "GBP")
    root = tmp_path / "desk"
    root.mkdir()
    names = [*["rsi2"] * 3, "inc_board x", *["zoo_vwap"] * 20]
    rows, moments = ["execution_id,order_id,symbol,quantity,price,day"], dict[str, datetime]()
    for n, name in enumerate(names):
        day = date(2026, 11, 2) + timedelta(days=n)
        book.record_rates(root, day, {"GBP": Decimal(1)})
        prices = ("100", "100") if name.startswith("zoo") else ("101", "99")
        for leg, shares, price in (("", 10, prices[0]), ("-sell", -10, prices[1])):
            order = f"{day:%Y%m%d}-{name}-{line.symbol}{leg}"
            rows.append(f"{n}{leg},{order},{line.symbol},{shares},{price},{day}")
            moments[order] = datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)
    (root / "ledger.csv").write_text("\n".join(rows) + "\n", "utf-8")
    monkeypatch.setattr(order_times, "first_fills", lambda _root: moments)
    monkeypatch.setattr(slippage, "stored", lambda _home: lambda _line, _at: Decimal(100))
    trips = book.round_trips(root, (line,))
    own, practice = trips[:4], trips[4:]
    assert len(practice) == 20

    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.splitlines()
    pot = json.loads((root / "fill_costs_pot.json").read_text("utf-8"))
    assert pot["fills"] == 8, "the machinery test's fills are counted in the pot's cost"
    assert pot["verdict"] == "over" and Decimal(pot["measured_pct"]) == 1
    kept = [json.loads(s) for s in (root / "fill_costs.jsonl").read_text("utf-8").splitlines()]
    assert {r["strategy"]: r["fills"] for r in kept}["zoo_vwap"] == 40

    whole = sum((t.profit for t in own), Decimal(0))
    for cut in ("strategy", "line"):
        (told,) = [s for s in said if s.startswith(f"earned by {cut}, after every cost:")]
        assert "zoo" not in told and f"whole £{whole:+.2f} over 4 closed trades" in told, told
    apart = sum((t.profit for t in practice), Decimal(0))
    (told,) = [s for s in said if "machinery test" in s]
    assert f"£{apart:+.2f} over 20 closed trades" in told, told

    (root / "ledger.csv").write_text("\n".join([rows[0], *rows[9:]]) + "\n", "utf-8")
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    pot = json.loads((root / "fill_costs_pot.json").read_text("utf-8"))
    assert (pot["fills"], pot["verdict"]) == (0, "unjudged"), "the zoo alone judged the pot"
    assert "after every cost: none, no closed trade" in capsys.readouterr().out
