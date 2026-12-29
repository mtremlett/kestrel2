"""What each strategy and each line has earned on paper after every cost, told each night."""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, order_times
from desk.lines import LINES
from lab import slippage


def test_the_nightly_measure_says_what_each_strategy_and_line_earned_after_costs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two closed trades and one open: each cut adds up to the whole, and the open one is out."""
    first, second = [x for x in LINES if x.currency == "GBP"][:2]
    root = tmp_path / "desk"
    root.mkdir()
    monkeypatch.setattr(order_times, "first_fills", lambda _root: {})
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    assert "after every cost: none, no closed trade" in capsys.readouterr().out
    rows = (
        ("a", f"20261201-rsi2-{first.symbol}", first.symbol, 10, 100, "2026-12-01"),
        ("b", f"20261201-donchian-{second.symbol}", second.symbol, 10, 100, "2026-12-01"),
        ("c", f"20261202-rsi2-{first.symbol}-sell", first.symbol, -10, 110, "2026-12-02"),
        ("d", f"20261202-donchian-{second.symbol}-sell", second.symbol, -10, 90, "2026-12-02"),
        ("e", f"20261203-trend-{first.symbol}", first.symbol, 5, 100, "2026-12-03"),
    )
    head = "execution_id,order_id,symbol,quantity,price,day"
    text = "\n".join([head, *(",".join(map(str, r)) for r in rows)]) + "\n"
    (root / "ledger.csv").write_text(text, "utf-8")
    for day in (date(2026, 12, n) for n in (1, 2, 3)):
        book.record_rates(root, day, {"GBP": Decimal(1)})
    trips = book.round_trips(root, (first, second))
    assert len(trips) == 2 and trips[0].profit > 0 > trips[1].profit
    whole = sum((t.profit for t in trips), Decimal(0))
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    said = capsys.readouterr().out.splitlines()
    for cut, names in (
        ("strategy", ("rsi2", "donchian")),
        ("line", (first.symbol, second.symbol)),
    ):
        told = [s for s in said if s.startswith(f"earned by {cut}, after every cost:")]
        assert len(told) == 1, f"nothing says what each {cut} earned on paper: {said}"
        for name, trip in zip(names, trips, strict=True):
            pounds = re.escape(f"{name} £{trip.profit:+.2f}")
            assert re.search(rf"\b{pounds}(?!\d)", told[0]), told[0]
        assert "trend" not in told[0], "a holding still open is told as earned"
        assert f"whole £{whole:+.2f} over 2 closed trades" in told[0], told[0]
    with (root / "ledger.csv").open("a", encoding="utf-8") as ledger:
        ledger.write(f"f,20261204-trend-{first.symbol}-sell,{first.symbol},-5,120,2026-12-04\n")
    assert slippage.main({"KESTREL2_DATA": str(tmp_path)}) == 0
    assert "earned: 1 fills await their day's rate" in capsys.readouterr().out
