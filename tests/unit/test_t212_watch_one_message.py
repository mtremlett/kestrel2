"""The RSI and CCI readings of one look are one message (RB-1146, his 29 Dec)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
import test_t212_watch as life

from desk import t212_readings, t212_watch
from desk.lines import Line
from desk.t212_track import live

OTHER = "IE00B4ND3602"
LINES = {life.ISIN: life.LINE, OTHER: Line("TSU", "LSE", "GBP", 1, isin=OTHER)}


def _look(phone: life.Phone, minute: int) -> list[str]:
    """What one look sends of RSI and CCI, every span of both holdings rising."""
    phone.said = []
    at = life.AT + timedelta(minutes=minute)
    read = life._fresh(lambda _line, _span: life._bars(range(100, 130)), at)
    daily, account = life._bars([100, 101] * 30, under=3), life._client(10, 100, 97, 10)
    t212_watch.watch(phone.home, account, LINES, read, lambda _line: daily, phone.post, at)
    return [words for words in phone.said if "RSI" in words or "CCI" in words]


def test_every_reading_of_a_look_is_one_message_with_a_line_for_each_holding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (one,), prices = live(life._client(10, 100, 97, 10))
    both = [one, replace(one, isin=OTHER, ticker="TSU")]
    at_cost = dict.fromkeys(LINES, prices[life.ISIN])
    monkeypatch.setattr(t212_watch, "live", lambda _client: (both, at_cost))
    phone = life.Phone(tmp_path)
    phone.out = True
    with pytest.raises(ValueError, match="not delivered"):
        _look(phone, 0)
    phone.out = False
    said = _look(phone, 3)  #: what was refused is told whole
    assert len(said) == 1, f"{len(said)} messages for the readings of one look"
    for ticker in ("TST", "TSU"):
        (line,) = [words for words in said[0].split("\n") if ticker in words and "RSI" in words]
        assert "CCI" in line and all(span in line for span in ("5m", "15m", "1h", "4h", "1d"))
    assert _look(phone, 6) == []
    #: past what Telegram takes, whole lines go on to a further message: none is cut off
    monkeypatch.setattr(t212_readings, "LONGEST", len(said[0]) - 1)
    split = _look(life.Phone(tmp_path / "long"), 0)
    assert [words.split("\n")[1:] for words in split] == [[x] for x in said[0].split("\n")[1:]]
