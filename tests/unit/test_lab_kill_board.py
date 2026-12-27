"""The kill board's fall line: written from the strategy's own backtest, before its first trade."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from lab import judge_book, kill_board

T = kill_board.Trade


def test_a_paper_fall_past_one_and_a_half_times_its_backtests_deepest_is_named_and_one_short_of_it_is_not(  # noqa: E501 - the box's named check
) -> None:
    """A backtest falling from 120 to 90 at worst (a quarter) writes a line at 37.5 per cent."""
    on = date(2026, 12, 25)
    deaths = kill_board.written([10_000, 12_000, 9_000, 13_000, 11_700], on)
    assert deaths.fall == pytest.approx(0.375)
    assert deaths.written == on
    assert kill_board.broken(deaths, [10_000, 11_000, 7_040]) == ""  # 36 per cent
    said = kill_board.broken(deaths, [10_000, 11_000, 6_820])  # 38 per cent
    assert "38.0%" in said and "37.5%" in said and "25.0%" in said
    with pytest.raises(ValueError, match="never fell"):
        kill_board.written([10_000, 10_500, 11_000], on)


def test_a_paper_turnover_past_twice_its_backtests_is_named_broken_and_one_short_of_it_is_not() -> (
    None
):  # noqa: E501 - the box's named check
    """A backtest trading three times its account a year writes a turnover line at six."""
    on = date(2026, 12, 25)
    line = kill_board.turnover_written(3.0, on)
    assert line.turnover == pytest.approx(6.0)
    assert line.backtest_turnover == pytest.approx(3.0)
    assert line.written == on
    assert kill_board.turnover_broken(line, 5.9) == ""
    said = kill_board.turnover_broken(line, 6.5)
    assert "6.5" in said and "6.0" in said and "3.0" in said
    with pytest.raises(ValueError, match="never traded"):
        kill_board.turnover_written(0.0, on)


def test_a_paper_cost_a_trade_past_one_and_a_quarter_times_its_backtests_is_named_and_one_inside_it_is_not() -> (  # noqa: E501 - the box's named check
    None
):
    """RB-788: the cost line is 1.25 times the backtest's paid against schedule."""
    on = date(2026, 12, 26)
    line = kill_board.cost_written([T(3, 2), T(5, 6)], on)
    assert line.times == pytest.approx(1.25) and line.backtest_times == pytest.approx(1.0)
    assert line.written == on
    words = kill_board.cost_broken(line, [T(13, 10)])
    assert words.startswith("broken") and "1.30" in words and "1.25" in words
    assert kill_board.cost_broken(line, [T(12, 10)]) == ""
    assert kill_board.cost_broken(line, []) == ""
    with pytest.raises(ValueError, match="cost"):
        kill_board.cost_written([T(0, 5)], on)
    with pytest.raises(ValueError, match="cost"):
        kill_board.cost_written([], on)


def test_a_paper_record_moving_with_the_index_past_its_backtests_line_is_named_broken() -> None:
    """The fourth death: a strategy that has become the market under another name."""
    index = [0.01, -0.02, 0.015, -0.005, 0.02, -0.01, 0.005, -0.015]
    own = [0.01, 0.01, -0.01, 0.02, -0.02, 0.0, 0.01, -0.01]
    backtest = [i / 2 + o for i, o in zip(index, own, strict=True)]
    line = kill_board.index_written(backtest, index, date(2026, 12, 26))
    assert 0.0 < line.correlation < 1.0
    assert line.written == date(2026, 12, 26)
    words = kill_board.index_broken(line, index, index)
    assert "broken" in words and "2026-12-26" in words
    assert kill_board.index_broken(line, [-i for i in index], index) == ""
    assert kill_board.index_broken(line, [], []) == ""
    assert kill_board.index_broken(line, index[:4], index[:4]) == ""
    with pytest.raises(ValueError, match="flat"):
        kill_board.index_written([0.0] * len(index), index, date(2026, 12, 26))


def test_an_index_record_of_another_length_is_refused_not_called_unbroken() -> None:
    """Misaligned days are a data fault: raised, never read as 'within the line'."""
    index = [0.01, -0.02, 0.015, -0.005, 0.02, -0.01, 0.005, -0.015]
    own = [i + 0.01 * k for k, i in enumerate(index)]
    line = kill_board.index_written(own, index, date(2026, 12, 26))
    with pytest.raises(ValueError, match="length"):
        kill_board.index_broken(line, index, index[:-1])
    with pytest.raises(ValueError, match="length"):
        kill_board.index_written(index, index[:-1], date(2026, 12, 26))


def test_the_four_death_lines_are_one_file_written_before_the_first_ticket_and_a_break_names_its_line() -> (  # noqa: E501 - the box's named check
    None
):
    """One dated file of four lines; no file or a late one refuses a ticket; a break names it."""
    on = date(2026, 12, 26)
    index = [0.01, -0.02, 0.015, -0.005, 0.02, -0.01, 0.005, -0.015]
    own = [0.01, 0.01, -0.01, 0.02, -0.02, 0.0, 0.01, -0.01]
    moves = [i / 2 + o for i, o in zip(index, own, strict=True)]
    file = kill_board.death_file(
        "g1403",
        kill_board.Record([10_000, 12_000, 9_000, 13_000, 11_700], [T(1, 1)], 3.0, moves, index),
        on,
    )
    assert file.strategy == "g1403" and file.written == on
    calm = kill_board.lines_broken(
        file, kill_board.Record([10_000, 11_000, 10_500], [T(1, 1)], 4.0, moves, index)
    )
    assert calm == ()
    said = kill_board.lines_broken(
        file, kill_board.Record([10_000, 11_000, 6_820], [T(1, 1)], 4.0, [-i for i in index], index)
    )
    assert len(said) == 1, said
    assert said[0].startswith("fall") and "g1403" in said[0] and "37.5%" in said[0]
    assert "no death file" in kill_board.ticket_refused(None, "g1403", date(2026, 12, 27))
    assert kill_board.ticket_refused(file, "g81", date(2026, 12, 27)) != ""
    assert kill_board.ticket_refused(file, "g1403", on) != ""
    assert kill_board.ticket_refused(file, "g1403", date(2026, 12, 27)) == ""


def test_the_fall_line_tells_its_false_stops_a_year_on_planted_true_and_dead_strategies() -> None:
    """Planted strategies of a known Sharpe, each against its own fall line, next year read."""
    true = kill_board.false_stops(seed=7, strategies=400, sharpe=1.0)
    assert 0.0 < true < 1.0
    assert kill_board.false_stops(seed=7, strategies=400, sharpe=1.0) == true
    assert kill_board.false_stops(seed=7, strategies=400, sharpe=0.0) > true
    assert kill_board.false_stops(seed=7, strategies=400, sharpe=10.0) == 0.0
    with pytest.raises(ValueError, match="strateg"):
        kill_board.false_stops(seed=7, strategies=0, sharpe=1.0)


def test_a_strategys_four_death_lines_are_kept_once_dated_and_read_back_and_a_different_set_is_refused(  # noqa: E501 - the box's named check
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-788: the four lines are written into one file before the first ticket, read back the same,
    never rewritten with other numbers; a strategy with no file reads None. A write cut short
    leaves the file as it was, every strategy's lines still read."""
    on = date(2026, 12, 26)
    board = kill_board.Board(
        kill_board.written([100.0, 80.0, 120.0], on),
        kill_board.cost_written([T(2, 1)], on),
        kill_board.turnover_written(3.0, on),
        kill_board.index_written([0.01, -0.02, 0.03, 0.0], [0.02, -0.01, 0.01, 0.01], on),
    )
    kill_board.keep(tmp_path, "dual momentum", board)
    kill_board.keep(tmp_path, "dual momentum", board)
    assert kill_board.kept(tmp_path, "dual momentum") == board
    assert kill_board.kept(tmp_path, "trend blend") is None
    other = kill_board.Board(
        board.fall, board.cost, kill_board.turnover_written(5.0, on), board.index
    )
    with pytest.raises(ValueError, match="dual momentum"):
        kill_board.keep(tmp_path, "dual momentum", other)
    assert kill_board.kept(tmp_path, "dual momentum") == board
    whole = Path.write_text

    def cut(path: Path, text: str, encoding: str) -> int:
        whole(path, text[: len(text) // 2], encoding=encoding)
        raise OSError("the disk is full")

    monkeypatch.setattr(Path, "write_text", cut)
    with pytest.raises(OSError, match="full"):
        kill_board.keep(tmp_path, "trend blend", board)
    assert kill_board.kept(tmp_path, "dual momentum") == board
    assert kill_board.kept(tmp_path, "trend blend") is None


def test_the_index_line_tells_its_false_stops_a_year_on_planted_strategies_kept_and_turned_into_the_index() -> (  # noqa: E501 - a ticked box's named check
    None
):
    """RB-788: planted strategies still their own bet, next year read, the share stopped."""
    own = kill_board.index_stops(seed=7, strategies=200, correlation=0.2)
    assert 0.0 <= own < 0.1
    assert kill_board.index_stops(seed=7, strategies=200, correlation=0.2) == own
    with pytest.raises(ValueError, match="strateg"):
        kill_board.index_stops(seed=7, strategies=0, correlation=0.2)


def test_the_index_line_tells_how_often_it_stops_a_strategy_still_its_own_and_one_become_the_index() -> (  # noqa: E501 - the box's named check
    None
):
    """RB-788: a strategy become its index is stopped near always, one still its own seldom."""
    assert kill_board.index_stops(seed=7, strategies=200, correlation=0.95) > 0.9
    assert kill_board.index_stops(seed=7, strategies=200, correlation=0.2) < 0.1


def test_one_share_at_the_schedules_cost_breaks_no_cost_line_and_one_at_twice_it_does(
    tmp_path: Path,
) -> None:
    """RB-1006: the line is written from million pound trades; one share of 100 pounds is judged
    against the schedule's charge at its own size, never against the big trade's share."""
    schedule = judge_book.Costs()
    big, one = 100_000_000, 10_000  #: a million pounds and one 100 pound share, in pence
    backtest = [T(schedule.of(big), schedule.of(big))] * 3
    line = kill_board.cost_written(backtest, date(2026, 12, 24))
    fair = T(schedule.of(one), schedule.of(one))
    dear = T(2 * schedule.of(one), schedule.of(one))
    assert kill_board.cost_broken(line, [fair]) == ""
    assert kill_board.cost_broken(line, [dear]).startswith("broken")
    kill_board.keep(
        tmp_path,
        "s",
        kill_board.Board(
            kill_board.written([100.0, 80.0, 120.0], date(2026, 12, 24)),
            line,
            kill_board.turnover_written(3.0, date(2026, 12, 24)),
            kill_board.index_written(
                [0.01, -0.02, 0.03, 0.0], [0.02, -0.01, 0.01, 0.01], date(2026, 12, 24)
            ),
        ),
    )
    old = json.loads((tmp_path / kill_board.DEATH_LINES_FILE).read_text(encoding="utf-8"))
    old["s"]["cost"] = {"cost": 0.003, "backtest_cost": 0.002, "written": "2026-12-24"}
    (tmp_path / kill_board.DEATH_LINES_FILE).write_text(json.dumps(old), encoding="utf-8")
    with pytest.raises(ValueError, match="old sense"):
        kill_board.kept(tmp_path, "s")
