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


def test_a_us_line_is_folded_from_its_streamed_minutes_and_a_mute_one_is_named_never_asked(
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
        # the third line's stream began late: three minutes, short of any whole five-minute bar
        held.timed(
            lines[2],
            keeper_live.MINUTES,
            [minute(us - timedelta(minutes=10 - k), k) for k in range(3)],
        )
    asked: list[str] = []

    def history(line: Line, _when: datetime) -> tuple[Five, ...]:
        asked.append(line.symbol)
        seven = Decimal(7)
        return (Five(us - timedelta(minutes=5), seven, seven, seven, seven, 1),)

    told = keeper_live.rounds(hot, lines, us, history, lambda *_: (), keeper.SETTLED)
    got = {line: bars.sources(hot, line, bars.FIVE) for line in lines}
    assert [sum(n.values()) for n in got.values()] == [2, 2, 0]
    assert [bars.Source.ROLLUP_1M in n for n in got.values()] == [True, True, False]
    assert asked == [] and "2 of 3 lines kept" in told[0][0] and not told[0][1]
    assert "U2: no streamed minutes this session" in told[0][0]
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


def test_a_us_line_settled_after_the_close_is_asked_of_the_history_and_kept_as_ibkrs(
    tmp_path: Path,
) -> None:
    after = datetime(2026, 11, 16, 21, 10, tzinfo=UTC)  # New York closed at 21:00, inside SETTLED
    line = Line("U0", "US", "USD", 1)
    hot = tmp_path / keeper.HOT
    seven = Decimal(7)
    five = Five(after - timedelta(minutes=15), seven, seven, seven, seven, 1)
    told = keeper_live.rounds(hot, [line], after, lambda *_: (five,), lambda *_: (), keeper.SETTLED)
    assert bars.sources(hot, line, bars.FIVE) == {bars.Source.IBKR: 1}
    assert "1 of 1 lines kept" in told[0][0]


def test_a_us_open_with_no_whole_five_minute_bar_yet_is_no_miss_and_asks_nothing(
    tmp_path: Path,
) -> None:
    lines = [Line(f"U{k}", "US", "USD", 1) for k in range(2)]
    asked: list[str] = []

    def history(line: Line, _when: datetime) -> tuple[Five, ...]:
        asked.append(line.symbol)
        return ()

    for minutes, miss in ((0, False), (6, False), (7, True)):
        at = datetime(2026, 11, 16, 14, 30, tzinfo=UTC) + timedelta(minutes=minutes, seconds=1)
        told = keeper_live.rounds(
            tmp_path / keeper.HOT, lines, at, history, lambda *_: (), keeper.SETTLED
        )
        assert (
            told[0][1] is miss
        )  # at the open nothing is owed; a bar's wait over, silence is a miss
    assert asked == []


def test_a_us_line_settled_after_the_close_is_folded_from_its_streamed_minutes_never_asked(
    tmp_path: Path,
) -> None:
    after = datetime(2026, 11, 16, 21, 10, tzinfo=UTC)  # New York closed at 21:00, inside SETTLED
    held_line, bare = Line("U0", "US", "USD", 1), Line("U1", "US", "USD", 1)
    hot = tmp_path / keeper.HOT
    one = Decimal(5)
    close = datetime(2026, 11, 16, 21, 0, tzinfo=UTC)
    with bars.writing(hot, bars.Source.IBKR) as held:
        at = [close - timedelta(minutes=10 - k) for k in range(10)]
        held.timed(
            held_line,
            keeper_live.MINUTES,
            [Timed(keeper_live.MINUTES, t, one, one, one, one, 1) for t in at],
        )
    asked: list[str] = []
    seven = Decimal(7)

    def history(line: Line, _when: datetime) -> tuple[Five, ...]:
        asked.append(line.symbol)
        return (Five(close - timedelta(minutes=5), seven, seven, seven, seven, 1),)

    told = keeper_live.rounds(hot, [held_line, bare], after, history, lambda *_: (), keeper.SETTLED)
    assert asked == ["U1"]
    assert bars.sources(hot, held_line, bars.FIVE) == {bars.Source.ROLLUP_1M: 2}
    assert bars.sources(hot, bare, bars.FIVE) == {bars.Source.IBKR: 1}
    assert "2 of 2 lines kept" in told[0][0] and not told[0][1]
