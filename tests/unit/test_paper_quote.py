"""paper: a line's live quote, asked once through the one door and stamped (his 23 Dec)."""

from __future__ import annotations

import io
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import BinaryIO

import pytest

from desk import paper
from desk.lines import NO_TAX, Line

SMGB = Line("SMGB", "LSE", "GBP", 1, NO_TAX)
AT = datetime(2026, 12, 23, 14, 40, 5, tzinfo=UTC)


def _wired(monkeypatch: pytest.MonkeyPatch, answers: tuple[tuple[object, ...], ...]) -> list[bytes]:
    """The gateway's answers on a wire, the knock passed over; what the desk sends is kept."""
    sent: list[bytes] = []
    wire = b"".join(paper.message(*fields) for fields in answers)

    def dial(
        talk: Callable[[BinaryIO, paper.Send], object],
        seconds: float | None = None,  # noqa: ARG001  # reason: dial's signature
    ) -> object:
        return talk(io.BytesIO(wire), sent.append)

    monkeypatch.setattr(paper, "start", lambda _wire, _send, _door=None: 0)
    monkeypatch.setattr(paper, "dial", dial)
    return sent


def test_a_lines_live_quote_is_read_once_stamped_with_its_source_and_arrival_and_one_with_no_price_is_refused_by_name(  # noqa: E501  # reason: the card names it
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = _wired(
        monkeypatch,
        (
            ("1", "6", 1, 1, "101.25", "300", 0),  # the bid
            ("2", "6", 1, 0, "300"),  # a size: passed over
            ("1", "6", 1, 2, "101.30", "200", 0),  # the ask
            ("1", "6", 1, 4, "101.27", "5", 0),  # the last trade
            ("57", "1", 1),  # the snapshot is whole
        ),
    )
    got = paper.quote(SMGB, "212969319", "SMART", lambda: AT, paper.Door(paper.DESK))
    assert (got.bid, got.ask, got.last) == (Decimal("101.25"), Decimal("101.30"), Decimal("101.27"))
    assert got.received == AT and "IBKR paper" in got.source
    asked = {str(code).encode() for code in paper.READ_ONLY}
    assert sent and all(m[4:].split(b"\0")[0] in asked for m in sent)
    _wired(monkeypatch, (("1", "6", 1, 1, "-1.00", "0", 0), ("57", "1", 1)))
    with pytest.raises(ValueError, match="SMGB"):
        paper.quote(SMGB, "212969319", "SMART", lambda: AT, paper.Door(paper.DESK))
    _wired(monkeypatch, (("57", "1", 1),))
    with pytest.raises(ValueError, match="SMGB"):
        paper.quote(SMGB, "212969319", "SMART", lambda: AT, paper.Door(paper.DESK))
