"""The pot's kept cost, which the A-GATE reads, counts what its stop sales cost."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper, order_times
from desk.lines import LINES
from desk.spans import Five
from lab import cost_drift


def test_the_pots_kept_cost_counts_each_of_its_stop_sales_once_against_its_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Five buys at the market's price, then the first one's stop, its level 100, sold at 90
    on a day that opened at 101; the machinery test's stop sold at 50 the same day, and one
    with no kept level waits."""
    line = next(x for x in LINES if x.currency == "GBP")
    root = tmp_path / "desk"
    root.mkdir()
    first = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    ledger, moments = ["execution_id,order_id,symbol,quantity,price,day"], dict[str, datetime]()
    names = ["rsi2", "trend", "rsi2", "trend", "rsi2", "zoo_x"]
    for n, name in enumerate(names):
        at = first + timedelta(days=n)
        order = f"{at:%Y%m%d}-{name}-{line.symbol}"
        ledger.append(f"b{n},{order},{line.symbol},10,100,{at.date()}")
        moments[order] = at
    own, zoo = f"20261201-rsi2-{line.symbol}-stop", f"20261206-zoo_x-{line.symbol}-stop"
    sold = date(2026, 12, 7)
    ledger.append(f"s0,{own},{line.symbol},-10,90,{sold}")
    ledger.append(f"s1,{zoo},{line.symbol},-10,50,{sold}")
    ledger.append(f"s2,20261202-trend-{line.symbol}-stop,{line.symbol},-10,50,{sold}")
    (root / "ledger.csv").write_text("\n".join(ledger) + "\n", "utf-8")
    (root / "stops.csv").write_text(f"stop,level\n{own},100\n{zoo},100\n", "utf-8")
    with bars.writing(tmp_path / keeper.HOT) as round_:
        opens = [Decimal(100)] * len(names) + [Decimal(101)]
        round_.five(
            line,
            [Five(first + timedelta(days=n), o, o, o, o, 1) for n, o in enumerate(opens)],
        )
    monkeypatch.setattr(order_times, "first_fills", lambda _root: moments)

    kept_moment = {own: datetime(2026, 12, 7, 9, 0, tzinfo=UTC)}
    for timed in (dict[str, datetime](), kept_moment):
        moments.update(timed)
        assert cost_drift.main({"KESTREL2_DATA": str(tmp_path)}) == 0
        pot = json.loads((root / "fill_costs_pot.json").read_text("utf-8"))
        assert pot["fills"] == 6, f"the pot's stop sale is not counted once: {pot}"
        assert abs(Decimal(pot["measured_pct"]) - Decimal(10) / 6) < Decimal("0.0001"), pot
        assert pot["verdict"] == "over" and pot["through"] == "2026-12-07", pot
