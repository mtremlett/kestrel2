"""A record with no profit figure holds its side's buys over the week's turn too (RB-1285)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_paper import _gateway
from test_placing import AT, BUY_IT, SALE, _paper, _ready

from desk import book, day, venues
from desk.orders import Charges, Order, Refused, Sale

FRIDAY, MONDAY = AT.date() - timedelta(3), AT.date()
NIL, FREE = Decimal(0), Charges(*[Decimal(0)] * 5)
BLANK = day.Record(FRIDAY, None, FREE, NIL, ("A",), NIL, 0)
GOOD = day.Record(FRIDAY, NIL, FREE, NIL, (), NIL, 0, own=NIL, zoo=NIL, inc=NIL)
ZOO = replace(BUY_IT, order_id=f"{FRIDAY:%Y%m%d}-zoo_breakout-IITU", quantity=1)


def _sent(root: Path, at: datetime, order: Order | Sale, *kept: day.Record) -> str:
    """What the paper account's own door answers for the order that morning: the words of its
    refusal, or that it goes."""
    book._write(root / day.RECORDS, [day.HEADER, *map(day._row, kept)])
    (root / "checks.csv").write_text(f"at,result,found\n{at.isoformat()},clean\n", "utf-8")
    eve = venues.sessions("LSE", at.date() - timedelta(9), at.date())[-2]
    try:
        _paper(root, at)._cleared(replace(order, session=eve))
    except Refused as refused:
        return str(refused)
    return "goes"


def test_a_blank_friday_holds_mondays_buy_and_a_good_monday_lets_tuesdays_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _ready(tmp_path)
    _gateway(monkeypatch, *[[]] * 20)
    assert FRIDAY.isocalendar()[:2] != MONDAY.isocalendar()[:2]
    tuesday, thursday = AT + timedelta(1), date(2026, 11, 12)
    mended = replace(GOOD, day=MONDAY)
    assert _sent(root, AT, BUY_IT) == "goes", "a desk with no record yet"
    assert _sent(root, AT, BUY_IT, GOOD) == "goes", "a good Friday"
    assert _sent(root, AT, BUY_IT, replace(BLANK, day=thursday), GOOD) == "goes", "settled since"
    assert _sent(root, AT, SALE, BLANK) == "goes", "a sale is never held"
    #: each side by its own figure: the other side's blank holds nothing
    ours, theirs = replace(BLANK, own=NIL, inc=NIL), replace(BLANK, zoo=NIL)
    assert _sent(root, AT, BUY_IT, ours) == "goes" == _sent(root, AT, ZOO, theirs)
    for order, kept in ((BUY_IT, BLANK), (BUY_IT, theirs), (ZOO, BLANK), (ZOO, ours)):
        said = _sent(root, AT, order, kept)
        assert f"{FRIDAY} has no profit figure" in said, f"Monday's {order.order_id} {said}"
    assert _sent(root, tuesday, BUY_IT, BLANK, mended) == "goes", "a later good record settles it"
