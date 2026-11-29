"""The trend and market filters on a new buy (R-RUNNER-544, his 26 Nov): no buy in a line under
its own 200-day average, none while its venue's index is under its own; sales never filtered."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import day_send, trend
from desk.halt import Blocker
from desk.lines import Line
from desk.store import Bar

LINE = Line("ABC", "US", "USD", 1)


def _bars(last: int, days: int = 200) -> list[Bar]:
    """days closes at 100, the final one at last: above or under the 200-day average."""
    closes = [Decimal(100)] * (days - 1) + [Decimal(last)]
    return [Bar(date(2025, 1, 1) + timedelta(i), c, c, c, c, 1) for i, c in enumerate(closes)]


def _answer(tmp_path: Path, line: list[Bar], index: list[Bar]) -> tuple[str, Blocker] | None:
    return day_send.refusal(tmp_path, "o-1", LINE, {}, line, index)


def test_a_line_or_index_under_its_200_day_average_refuses_the_buy_and_says_why(
    tmp_path: Path,
) -> None:
    line = _answer(tmp_path, _bars(90), _bars(110))
    assert line and line[1] is Blocker.GATE and "ABC" in line[0] and "200-day" in line[0]
    index = _answer(tmp_path, _bars(110), _bars(90))
    assert index and index[1] is Blocker.GATE and "SPY" in index[0] and "200-day" in index[0]


def test_a_line_and_index_above_both_buy_and_too_short_a_history_cannot_say_under(
    tmp_path: Path,
) -> None:
    assert _answer(tmp_path, _bars(110), _bars(110)) is None
    assert _answer(tmp_path, _bars(90, 50), _bars(90, 50)) is None
    assert trend.INDEX == {"LSE": "ISF", "US": "SPY"}
