"""Many RSI alarms at once reach his phone as two short lines (RB-705, his 23 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import intraday, messenger, rsi_alarm
from desk.lines import Line
from desk.rollup import Candle

NOW = datetime(2026, 12, 21, 15, 15, tzinfo=UTC)  #: a Monday, London and New York both open


def _bars(last: int) -> list[Candle]:
    """Sixteen wavering fifteen-minute bars, then one long move, just finished."""
    closes, out = [Decimal(100)], list[Candle]()
    for step in [*[1, -1] * 8, last]:
        closes.append(closes[-1] + step)
    first = NOW - len(closes) * rsi_alarm.FIFTEEN
    for n, c in enumerate(closes):
        out.append(Candle(first + n * rsi_alarm.FIFTEEN, c, c, c, c, 1, "test"))
    return out


def test_many_alarms_at_once_are_two_short_lines_that_name_every_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lines = [Line(s, "US", "USD", 1) for s in ("AAA", "BBB", "CCC", "DDD", "EEE")]
    moves = dict(zip((ln.symbol for ln in lines), (20, 20, 20, -20, -20), strict=True))

    def session(_hot: Path, line: Line, _span: intraday.Span, _day: date) -> Sequence[Candle]:
        return _bars(moves[line.symbol])

    monkeypatch.setattr(intraday, "zoo_lines", lambda: tuple(lines))
    monkeypatch.setattr(intraday, "session", session)
    sent: list[str] = []

    def post(words: str) -> int:
        sent.append(words)
        return len(sent)

    def refuse(words: str) -> int:
        sent.append(words)
        raise messenger.Undelivered("refused")

    def short(words: str) -> None:
        rows = words.splitlines()
        assert len(rows) == 2, f"{len(rows)} lines for five alarms, two at the most: {words}"
        over, under = rows
        assert "overbought" in over.lower() and "oversold" in under.lower(), words
        assert all(s in over and s not in under for s in ("AAA", "BBB", "CCC")), words
        assert all(s in under and s not in over for s in ("DDD", "EEE")), words

    assert rsi_alarm.tell(tmp_path / "told", tmp_path, NOW, post) is not None
    assert len(sent) == 1
    short(sent.pop())
    # his phone refuses one message and then another: the two go again together, as two lines
    again, full = tmp_path / "again", dict(moves)
    for now_moving in (("AAA", "DDD"), ("BBB", "CCC", "EEE")):
        moves.update({s: full[s] if s in now_moving else 0 for s in full})
        with pytest.raises(messenger.Undelivered):
            rsi_alarm.tell(again, tmp_path, NOW, refuse)
    sent.clear()
    assert rsi_alarm.tell(again, tmp_path, NOW + timedelta(minutes=5), post) is not None
    assert len(sent) == 1
    short(sent.pop())
