"""The live five-minute round asks every line of every venue in session, whatever the daily asks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from desk import bars, keeper, keeper_live
from desk.bars import Five
from desk.lines import Line
from desk.spans import Timed

NOW = datetime(2026, 11, 16, 10, tzinfo=UTC)


def test_every_line_in_session_is_asked_its_five_minute_bar(tmp_path: Path) -> None:
    lines = [Line(f"S{k}", "LSE", "GBP", 1) for k in range(13)]
    asked: list[str] = []

    def ask(line: Line, _when: datetime) -> tuple[Five, ...]:
        asked.append(line.symbol)
        return ()

    told = keeper_live.rounds(tmp_path / keeper.HOT, lines, NOW, ask, lambda *_: (), keeper.SETTLED)
    assert sorted(asked) == sorted(line.symbol for line in lines) and len(told) == 1
    assert (
        keeper_live.rounds(
            tmp_path / keeper.HOT, lines, NOW + timedelta(hours=12), ask, ask, keeper.SETTLED
        )
        == []
    )


def test_a_us_session_whose_history_times_out_keeps_every_line_from_its_streamed_minutes(
    tmp_path: Path,
) -> None:
    us = datetime(2026, 11, 16, 15, 0, tzinfo=UTC)  # New York in session
    lines = [Line(f"U{k}", "US", "USD", 1) for k in range(3)]
    hot = tmp_path / keeper.HOT
    with bars.writing(hot, bars.Source.IBKR) as held:
        for line in lines:
            held.timed(
                line,
                keeper_live.MINUTES,
                [
                    Timed(
                        keeper_live.MINUTES,
                        us - timedelta(minutes=10 - k),
                        Decimal(10 + k),
                        Decimal(10 + k),
                        Decimal(10 + k),
                        Decimal(10 + k),
                        5,
                    )
                    for k in range(10)
                ],
            )
    asked: list[str] = []

    def times_out(line: Line, _when: datetime) -> tuple[Five, ...]:
        asked.append(line.symbol)
        raise TimeoutError("history farm")

    told = keeper_live.rounds(hot, lines, us, times_out, lambda *_: (), keeper.SETTLED)
    got = {line: bars.sources(hot, line, bars.FIVE) for line in lines}
    assert all(sum(n.values()) == 2 and bars.Source.ROLLUP_1M in n for n in got.values())
    assert not asked and "3 of 3 lines kept" in told[0][0] and not told[0][1]
    after = us + timedelta(
        hours=6, minutes=10
    )  # out of session: the history path is asked as today
    keeper_live.rounds(hot, lines, after, times_out, lambda *_: (), keeper.SETTLED)
    assert len(asked) == 3
