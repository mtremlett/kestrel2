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


def test_a_us_line_is_folded_from_its_streamed_minutes_and_any_other_is_asked_of_the_history(
    tmp_path: Path,
) -> None:
    us = datetime(2026, 11, 16, 15, 0, tzinfo=UTC)  # New York in session
    lines = [Line(f"U{k}", "US", "USD", 1) for k in range(3)]
    hot = tmp_path / keeper.HOT

    def minute(at: datetime, k: int) -> Timed:
        price = Decimal(10 + k)
        return Timed(keeper_live.MINUTES, at, price, price + 1, price - 1, price, 5)

    with bars.writing(hot, bars.Source.IBKR) as held:
        for line in lines[:2]:
            held.timed(
                line,
                keeper_live.MINUTES,
                [minute(us - timedelta(minutes=10 - k), k) for k in range(10)],
            )
        # the third line's only minute is yesterday's: today's stream has not reached it
        held.timed(lines[2], keeper_live.MINUTES, [minute(us - timedelta(days=1), 0)])
    asked: list[str] = []

    def history(line: Line, _when: datetime) -> tuple[Five, ...]:
        asked.append(line.symbol)
        seven = Decimal(7)
        return (Five(us - timedelta(minutes=5), seven, seven, seven, seven, 1),)

    told = keeper_live.rounds(hot, lines, us, history, lambda *_: (), keeper.SETTLED)
    got = {line: bars.sources(hot, line, bars.FIVE) for line in lines}
    assert [sum(n.values()) for n in got.values()] == [2, 2, 1]
    assert [bars.Source.ROLLUP_1M in n for n in got.values()] == [True, True, False]
    assert asked == ["U2"] and "3 of 3 lines kept" in told[0][0] and not told[0][1]
    first = bars.five(hot, lines[0], us - timedelta(minutes=10), us)[0]
    assert (first.open, first.high, first.low, first.close, first.volume) == (
        Decimal(10),
        Decimal(15),
        Decimal(9),
        Decimal(14),
        25,
    )  # minutes 0..4: first open, highest high, lowest low, last close, summed size


def test_a_us_session_whose_history_times_out_keeps_every_line_from_its_streamed_minutes(
    tmp_path: Path,
) -> None:
    us = datetime(2026, 11, 16, 15, 0, tzinfo=UTC)
    lines = [Line(f"U{k}", "US", "USD", 1) for k in range(3)]
    hot = tmp_path / keeper.HOT
    one = Decimal(5)
    with bars.writing(hot, bars.Source.IBKR) as held:
        for line in lines:
            at = [us - timedelta(minutes=10 - k) for k in range(10)]
            held.timed(
                line,
                keeper_live.MINUTES,
                [Timed(keeper_live.MINUTES, t, one, one, one, one, 1) for t in at],
            )

    def stalled(_line: Line, _when: datetime) -> tuple[Five, ...]:
        raise TimeoutError("the history farm did not answer")

    told = keeper_live.rounds(hot, lines, us, stalled, lambda *_: (), keeper.SETTLED)
    assert "3 of 3 lines kept" in told[0][0] and not told[0][1]
    assert all(bars.sources(hot, line, bars.FIVE) == {bars.Source.ROLLUP_1M: 2} for line in lines)
