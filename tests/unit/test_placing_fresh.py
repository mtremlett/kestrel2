"""placing: an order's freshness is read from its own session, never from its id."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_paper import _gateway
from test_placing import AT, BUY_IT, DATED, SALE, _paper, _ready

from desk import book, day
from desk.orders import Charges, Refused


def test_a_stale_order_is_refused_and_a_fresh_one_clears_whatever_its_id_says(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _ready(tmp_path)
    _gateway(monkeypatch, [])
    stale = replace(BUY_IT, order_id=f"{AT:%Y%m%d}-rsi2-IITU", session=AT.date())  # id looks fresh
    with pytest.raises(Refused, match="the one it is dated"):
        _paper(root)._cleared(stale)
    fresh = replace(BUY_IT, order_id="20200101-rsi2-IITU", session=DATED)  # id looks ancient
    assert _paper(root)._cleared(fresh)[0].line.symbol == "IITU"


def test_no_buy_goes_the_day_after_a_day_with_no_profit_figure_and_a_sale_still_goes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-409: a withheld profit leaves the week's loss limit judged on incomplete figures, so
    no buy goes until a later record has a figure. A sale is never refused for it."""
    root = _ready(tmp_path)
    _gateway(monkeypatch, [], [])
    monday, tuesday = AT, AT + timedelta(1)
    (root / "checks.csv").write_text(f"at,result,found\n{tuesday.isoformat()},clean\n", "utf-8")
    free = Charges(*[Decimal(0)] * 5)
    lost = day.Record(monday.date(), None, free, Decimal(0), ("A",), Decimal(0), 0)
    book._write(root / day.RECORDS, [day.HEADER, day._row(lost)])
    broker = _paper(root, tuesday)
    with pytest.raises(Refused, match="no profit figure"):
        broker._cleared(replace(BUY_IT, session=monday.date()))
    broker._cleared(replace(SALE, session=monday.date()))
    friday = replace(lost, day=monday.date() - timedelta(3))  # nor does a new week (RB-1285)
    book._write(root / day.RECORDS, [day.HEADER, day._row(friday)])
    (root / "checks.csv").write_text(f"at,result,found\n{monday.isoformat()},clean\n", "utf-8")
    with pytest.raises(Refused, match="no profit figure"):
        _paper(root, monday)._cleared(replace(BUY_IT, session=DATED))
