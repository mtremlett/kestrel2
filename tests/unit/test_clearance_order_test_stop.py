"""One order test's leftover stop parks its own line, never the other market's whole run."""

from dataclasses import replace
from pathlib import Path

import pytest
from test_clearance import NOW, TEN
from test_reports import LISTED, OURS

from desk import book, clearance, listing, paper
from desk.orders import Refused
from desk.paper import Account


def test_the_other_markets_order_test_stop_does_not_stop_every_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """29 Dec 15:12: the London run's resting stop refused every order of the New York run."""
    root = tmp_path / clearance.BESIDE
    root.mkdir()
    row = "C1,20261113-conf-AAPL,AAPL,10,171.5,2026-11-13"
    (root / book.LEDGER).write_text(",".join(book.COLUMNS) + "\n" + row, encoding="utf-8")
    london = replace(OURS, client="223", number="9")

    def checked(order: paper.Resting) -> None:
        """The New York run's own check, through its own client."""
        answers = iter((LISTED, Account((TEN,), (order,))))
        monkeypatch.setattr(listing, "read", lambda lines, _door: next(answers) if lines else {})
        monkeypatch.setattr(paper, "read", lambda _door: next(answers))
        clearance.check(root, NOW, paper.Door(232))

    checked(london)
    clearance.require(root, NOW, "a-new-york-buy", "NVDA")
    with pytest.raises(Refused):
        clearance.require(root, NOW, "its-own-line", "AAPL")
    for other in (replace(london, client="0"), replace(london, shares=london.shares + 1)):
        checked(other)
        with pytest.raises(Refused):
            clearance.require(root, NOW, "a-new-york-buy", "NVDA")
