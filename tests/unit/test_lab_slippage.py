"""The slippage command: fixture fills with a known slip give that slip, and the model's charge."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars, keeper, orders, orders_parts
from desk.broker import Fill
from desk.lines import LINES
from desk.store import Bar
from lab import slippage

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "DECISIONS.md"
LINE = LINES[0]
DAY = date(2026, 11, 10)
CLOSE = Decimal(100)


def _fill(n: str, shares: int, price: str, order: str = "o-x-1", day: date = DAY) -> Fill:
    return Fill(n, order, LINE.symbol, shares, Decimal(price), day)


def _bars(_line: object) -> list[Bar]:
    return [Bar(DAY, CLOSE, CLOSE, CLOSE, CLOSE, 1)]


def test_known_slips_are_measured_beside_the_models_charge() -> None:
    fills = [
        _fill("a", 10, "100.20"),  # bought 0.2% over the close
        _fill("b", -10, "99.90", "o-x-1-stop"),  # stop sold 0.1% under
        _fill("c", 5, "100", day=date(2026, 11, 11)),  # no bar yet
    ]
    rows, waiting = slippage.measure(fills, _bars)
    assert waiting == 1
    (row,) = rows
    assert row.fills == 2 and row.measured == Decimal("0.0015")
    model = [
        slippage.charge(LINE, fills[0]),
        slippage.charge(LINE, fills[1]),
    ]
    assert row.model == sum(model) / 2
    buy = orders.charges(LINE, orders.Leg.BUY, 10, Decimal("100.20"), Decimal(1))
    assert model[0] * 10 * Decimal("100.20") == buy.spread + buy.slippage
    assert model[1] > model[0] * 3 / 2  # a stop slips further than a buy
    assert row.gap == row.measured - row.model
    assert "1 waiting" in slippage.report(rows, waiting)


def test_a_fill_of_no_line_is_refused() -> None:
    odd = Fill("z", "o-x-1", "NOSUCH", 1, CLOSE, DAY)
    with pytest.raises(ValueError, match="NOSUCH"):
        slippage.measure([odd], _bars)


def test_the_closes_are_read_from_the_daily_database(tmp_path: Path) -> None:
    with bars.writing(tmp_path / keeper.HOT) as round_:
        round_.daily(LINE, _bars(LINE))
    assert slippage.stored(tmp_path)(LINE) == tuple(_bars(LINE))


def test_the_ledgers_measured_slippage_is_set_beside_the_cost_model() -> None:
    """Easing 8: the report's last word sets every fill's slip beside the model's charge, and
    DECISIONS quotes that line from the paper ledger, with the model's assumed rates as the
    code holds them; a measured slip over the model names the MONEY box that follows it up."""
    fills = [_fill("a", 10, "100.20"), _fill("b", 10, "100")]
    said = slippage.report(*slippage.measure(fills, _bars)).splitlines()[-1]
    model = slippage.charge(LINE, fills[0]) / 2 + slippage.charge(LINE, fills[1]) / 2
    gap = (Decimal("0.001") - model) * 100
    assert said == f"all lines: measured 0.1000% model {model * 100:.4f}% gap {gap:+.4f}%"
    rows = slippage.measure(fills, _bars)[0]
    (own,) = slippage.measure([fills[0]], _bars)[0]
    assert slippage.spread(rows) is not None and slippage.spread((own,)) is None
    gaps = [Decimal("0.002") - slippage.charge(LINE, fills[0]), -slippage.charge(LINE, fills[1])]
    assert rows[0].gaps == tuple(gaps)
    sd = abs(gaps[0] - gaps[1]) / Decimal(2).sqrt()
    assert slippage.spread(rows) == (sd, sd / Decimal(2).sqrt())
    assert f"gap spread {sd * 100:.4f}% standard error" in slippage.report(rows, 0)
    assert slippage.report((), 2).splitlines()[-1] == "all lines: no fill measured, 2 waiting"
    entries = DECISIONS.read_text("utf-8").split("\n## ")
    (text,) = [e for e in entries if "money-costs-calibrated" in e.splitlines()[0]]
    got = re.search(r"all lines: measured (-?[\d.]+)% model ([\d.]+)% gap ([+-][\d.]+)%", text)
    assert got, "DECISIONS quotes no 'all lines' line of the ledger's report"
    measured, modelled, gap = (Decimal(n) for n in got.groups())
    assert measured - modelled == gap
    assert "HALF_SPREAD 0.05%" in text and "SLIPPAGE 0.05%" in text, "the rates of that day"
    (now,) = [e for e in entries if "money-cost-not-below-measured" in e.splitlines()[0]]
    assert f"HALF_SPREAD {orders_parts.HALF_SPREAD * 100:.2f}%" in now
    assert f"SLIPPAGE {orders_parts.SLIPPAGE * 100:.2f}%" in now
    if gap > 0:
        assert set(re.findall(r"money-[a-z-]+", text)) - {"money-costs-calibrated"}
