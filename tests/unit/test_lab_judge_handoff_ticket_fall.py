"""RB-788: a share bought on a strategy's own ticket is stopped by a fall line made at one share a
line, never by the line of its whole account; no fault in reading it holds back a sale."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_handoff import DAY, home  # noqa: F401 - the fixture, by this name
from test_lab_judge_handoff_death import DUAL, WIDE, WROTE, _handed, _lines
from test_lab_judge_trial import AFTER, BLEND, _answer

from desk import book, tickets
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import LINES, Line
from desk.store import Bar
from lab import judge_board, judge_handoff, judge_top, kill_board
from lab.judge_final import Verdict

FIRST = date(2021, 1, 4)
SLIDE = range(700, 711)  #: sessions in which every fund falls a fifth, long before the sealed year


def _door(times: str | None) -> judge_handoff.Door:
    """Every fund climbs but for the one slide; VUSA's last close is moved so many times, or is
    not there at all."""

    def door(line: Line) -> list[Bar]:
        days = (FIRST + timedelta(n) for n in range((DAY - FIRST).days + 1))
        bars, at = list[Bar](), Decimal(100)
        for k, day in enumerate(d for d in days if d.weekday() < 5):
            at *= Decimal("0.98") if k in SLIDE else Decimal("1.0005")
            close = round(at, 4)
            bars.append(Bar(day, close, close, close, close, 0))
        if line.symbol != "VUSA":
            return bars
        if times is None:
            return bars[:-1]
        return [*bars[:-1], replace(bars[-1], close=bars[-1].close * Decimal(times))]

    return door


def test_a_tickets_own_buy_is_stopped_by_a_fall_line_made_at_one_share(
    home: Path,  # noqa: F811 - the fixture above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One share bought on a ticket, its whole account's line a thousandth: a tenth down it stays;
    unreadable, what it no longer wants is still sold; four tenths down it is stopped for good."""
    root = home / ROOT
    for name in (BLEND, DUAL):
        _answer(home, Verdict.REFUSED, ("luck",), 2.0, name=name)
    monkeypatch.setattr(judge_board, "accept", lambda *_: None)  #: this night is before its filing
    monkeypatch.setattr(judge_top, "on_trial", lambda *_: (BLEND, DUAL))
    _lines(root, WIDE, replace(WIDE, fall=kill_board.Deaths(0.001, 0.0006, WROTE)))
    order = f"{DAY:%Y%m%d}-{tickets.FRONT}{DUAL}-VUSA"
    (vusa,) = {line for line in LINES if line.symbol == "VUSA"}
    book._record(root, [Fill("VUSA1.01", order, "VUSA", 1, _door("1")(vusa)[-1].close, DAY)])

    def night(times: str | None) -> str:
        """One hand-over at that price, and what it said."""
        capsys.readouterr()
        assert judge_handoff.main(home, _door(times), AFTER) == 0
        return capsys.readouterr().out

    night("0.9")
    assert _handed(root) == [BLEND, DUAL], "stopped by the line of its whole account"

    assert "VUSA has no close" in night(None)
    (_, unread) = tickets.handed(root).tickets
    assert (unread.symbols, unread.late) == (("CBU7",), DAY), "a sale held back, or a buy let go"

    said = night("0.6")
    assert _handed(root) == [BLEND], "a ticket's own buy past its fall line kept its ticket"
    assert "paper fell 40.0%, past the line 29.9%" in said  #: 1.5 times the slide of 19.9%

    assert "stopped on" in night("1")
    assert _handed(root) == [BLEND], "a stopped strategy came back when its price did"
