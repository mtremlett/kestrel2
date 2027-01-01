"""RB-1176: fills made before the sixty paper sessions never thin the pot's kept fill cost."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import book_parts, day_parts, order_times, orders
from desk.broker import Fill
from desk.lines import LINES
from desk.streak import NEEDED
from lab import slippage

START = date(2027, 1, 1)  #: the first clean day; the tenth in a row makes FIRST-LIGHT
FIRST = START + timedelta(NEEDED)  #: the first session counted after it
FAIR, DEAR = Decimal(100), Decimal(101)  #: at the market's price of 100, and a hundredth over it


def test_the_pots_kept_cost_is_judged_on_the_fills_inside_the_sixty_as_well_as_on_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    line = next(x for x in LINES if x.currency == "GBP")
    monkeypatch.setattr(slippage, "stored", lambda _home: lambda _line, _at: FAIR)

    def night(name: str, sessions: int, *made: tuple[date, int, Decimal]) -> dict[str, Any]:
        """The pot's record after a night whose ledger holds each (day, how many, price)."""
        root = tmp_path / name / "desk"
        root.mkdir(parents=True)
        none = Decimal(0)
        zero = orders.Charges(none, none, none, none, none)
        clean = [
            day_parts.Record(START + timedelta(n), none, zero, none, (), none, 0, (), 0)
            for n in range(NEEDED + sessions)
        ]
        kept = [day_parts._row(r) for r in clean]
        assert book_parts.add(root / day_parts.RECORDS, day_parts.HEADER, kept)
        rows, moments = ["execution_id,order_id,symbol,quantity,price,day"], dict[str, datetime]()
        for on, many, price in made:
            for n in range(many):
                order = f"{on:%Y%m%d}-rsi2-{line.symbol}-r{n}"
                rows.append(f"{on:%d}.{n},{order},{line.symbol},10,{price},{on}")
                moments[order] = datetime(on.year, on.month, on.day, 9, tzinfo=UTC)
        (root / "ledger.csv").write_text("\n".join(rows) + "\n", "utf-8")
        monkeypatch.setattr(order_times, "first_fills", lambda _root: moments)
        assert slippage.main({"KESTREL2_DATA": str(tmp_path / name)}) == 0
        pot: dict[str, Any] = json.loads((root / "fill_costs_pot.json").read_text("utf-8"))
        return pot

    before, last = FIRST - timedelta(1), FIRST + timedelta(2)
    early = night("early", 0, (before, 40, FAIR))
    assert (early["fills"], early["verdict"]) == (40, "within"), "no session has counted yet"
    fair = night("fair", 3, (before, 40, FAIR), (FIRST, 2, FAIR), (last, 3, FAIR))
    assert (fair["verdict"], fair["through"]) == ("within", str(last))

    thinned = night("thinned", 3, (before, 40, FAIR), (FIRST, 2, DEAR), (last, 3, DEAR))
    assert thinned["verdict"] == "over", f"fair fills before the sixty hid dear ones: {thinned}"
    assert (thinned["fills"], Decimal(thinned["measured_pct"])) == (5, Decimal(1))

    few = night("few", 3, (before, 40, FAIR), (FIRST, 4, FAIR))
    assert few["verdict"] == "unjudged", f"four fills inside the sixty are too few: {few}"
    dear = night("dear", 3, (before, 100, DEAR), (FIRST, 5, FAIR))
    assert dear["verdict"] == "over", f"fills over the limit were let off: {dear}"

    #: a stop's sale counts by its own day: one inside the sixty is the fifth fill, one before not
    for sold, fills in ((FIRST, 5), (before, 4)):
        stop = Fill("s", f"{before:%Y%m%d}-rsi2-{line.symbol}-stop", line.symbol, -10, FAIR, sold)
        monkeypatch.setattr(slippage, "stop_targets", lambda _home, one=stop: [(one, FAIR)])
        got = night(f"stop{fills}", 3, (before, 40, FAIR), (FIRST, 4, FAIR))
        assert got["fills"] == fills, f"a stop sold on {sold} was counted by another day: {got}"
