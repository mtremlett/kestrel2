"""The real stop put above the price paid (split from test_conformance.py, one file one job)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import ID, LISTED, MON, _plan

from desk import book, conformance, paper, placing
from desk.broker import Fill
from desk.listing import Listing


def test_the_real_stop_is_put_above_the_price_paid_and_sold_or_not_the_line_is_left_under_its_own(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    listed, run = LISTED["VUAG"], _plan(monkeypatch)
    shares = run.second.quantity
    assert isinstance(listed, Listing)
    paid = Fill("0001", ID.format(3), "VUAG", shares, Decimal("110.004"), MON.date())
    book._record(tmp_path, [paid])
    held, gone = (
        paper.Account((paper.Holding("DU1", "VUAG", "STK", "GBP", Decimal(shares)),), ()),
        paper.Account((), ()),
    )
    reads, settled, waited = iter([held, held, gone, gone]), list[object](), list[float]()
    monkeypatch.setattr(paper, "read", lambda _door: next(reads))
    monkeypatch.setattr(placing.Paper, "fills", lambda _: (paid,))
    monkeypatch.setattr(placing.Paper, "settle", lambda _, *asked: settled.append(asked))
    door = paper.Door(conformance.CLIENT)
    adapter = placing.Paper(LISTED, tmp_path, lambda: MON, door)
    fall = conformance._raised(adapter, tmp_path, listed, waited.append, door)
    fall(run.second)
    # 110.004 and a twentieth, down onto the broker's step, in the broker's pence; once it has
    # sold nothing is held, and the line is left under no stop
    name = f"{ID.format(3)}-stop"
    above: tuple[object, ...] = (
        listed,
        Decimal(shares),
        [],
        placing.Stop(Decimal(shares), Decimal("11550.00"), name),
    )
    assert (settled, waited) == ([above, (listed, Decimal(0), [], None)], [1])
    monkeypatch.setattr(
        paper, "read", lambda _door: held
    )  # it never sells: back under the buy's own stop
    assert fall(run.second) == conformance.STILL.format(name, conformance.WAITS)  # a finding
    assert len(waited) == 1 + conformance.WAITS
    assert settled[2:] == [
        above,
        (listed, Decimal(shares), [], placing.Stop(Decimal(shares), Decimal(9900), name)),
    ]
    reads = iter([held, gone, gone])  # the broker ends the raised stop as it is sent: it sold

    def ended(_: object, *asked: object) -> None:
        settled.append(asked)
        if len(settled) == 5:
            raise placing.Unprotected("the broker ended the stop, Filled")

    monkeypatch.setattr(paper, "read", lambda _door: next(reads))
    monkeypatch.setattr(placing.Paper, "settle", ended)
    fall(run.second)
    assert settled[4:] == [above, (listed, Decimal(0), [], None)]
    monkeypatch.setattr(paper, "read", lambda _door: gone)  # the buy bought nothing: no send
    with pytest.raises(ValueError, match="no share of it is held"):
        fall(run.second)
    assert len(settled) == 6
