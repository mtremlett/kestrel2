"""A line's minute bids and asks, asked of the broker read-only (RB-649)."""

from __future__ import annotations

import io
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from desk import history, paper
from desk.lines import LINES
from desk.store import Refused

VUAG = next(line for line in LINES if line.symbol == "VUAG")
IDTL = next(line for line in LINES if line.symbol == "IDTL")
DAY, NOON = date(2026, 11, 16), datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
FIRST = datetime(2026, 11, 12, 9, 30, tzinfo=UTC)
#: Bars of the broker's bid and ask: open is the minute's bid, close its ask, no volume.
ROWS = "|".join(
    f"{int(FIRST.timestamp()) + 60 * n}|{bid}|{ask}|{bid}|{ask}|-1|-1|-1"
    for n, (bid, ask) in enumerate((("110.10", "110.14"), ("110.11", "110.17")))
)
NONE = "4|2|9002|162|Historical Market Data Service error message:no quotes"


def test_a_lines_minute_bids_and_asks_are_asked_a_week_at_a_time_and_never_in_a_desk_round(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    told = ("176|20261116 12:00:00 Greenwich Mean Time", "9|1|7", "15|1|DU0000001")
    answers = (*told, f"17|9001|a|b|2|{ROWS}", NONE)
    wire = io.BytesIO(b"".join(paper.message(*m.split("|")) for m in answers))
    sent: list[bytes] = []
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, sent.append))
    got = history.quotes([(VUAG, DAY), (IDTL, DAY)], NOON)
    asked = [m[4:].decode().split("\0") for m in sent if m[4:].startswith(b"20\0")]
    assert [fields[3] for fields in asked] == ["VUAG", "IDTL"]
    for fields in asked:  #: quotes and not trades, by the minute, one week before the day
        assert fields[15:18] == ["20261116 00:00:00 UTC", "1 min", "7 D"] and "BID_ASK" in fields
        assert "TRADES" not in fields
    assert got[(VUAG, DAY)] == (
        (FIRST, Decimal("110.10"), Decimal("110.14")),
        (FIRST.replace(minute=31), Decimal("110.11"), Decimal("110.17")),
    )
    refused = got[(IDTL, DAY)]
    assert isinstance(refused, Refused) and "no quotes" in refused.reason
    count = len(sent)
    with pytest.raises(history.Busy):
        history.quotes([(VUAG, DAY)], datetime(2026, 11, 16, 8, 0, tzinfo=UTC))
    assert len(sent) == count, "nothing is asked while a desk round runs"


def test_a_silent_gateway_refuses_that_line_and_asks_no_other_on_the_wire(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    told = ("176|20261116 12:00:00 Greenwich Mean Time", "9|1|7", "15|1|DU0000001")
    wire = io.BytesIO(b"".join(paper.message(*m.split("|")) for m in told))
    sent: list[bytes] = []
    monkeypatch.setattr(paper, "dial", lambda talk: talk(wire, sent.append))
    real = paper.receive

    def receive(source: io.BytesIO) -> list[str]:
        if source.tell() == len(source.getvalue()):
            raise TimeoutError("silent")
        return real(source)

    monkeypatch.setattr(paper, "receive", receive)
    got = history.quotes([(VUAG, DAY), (IDTL, DAY)], NOON)
    assert all(isinstance(r, Refused) for r in got.values())
    assert "no quotes heard" in got[(VUAG, DAY)].reason and "silent" in got[(IDTL, DAY)].reason
    assert sum(m[4:].startswith(b"20\0") for m in sent) == 1
