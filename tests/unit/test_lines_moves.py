"""The eight large moves of RB-1281, each checked against a second source, are on record."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from desk.lines import ADJUSTED, TAG, Line
from desk.store import Bar
from desk.store_parts import moves
from lab import judge_rung_command, universe

#: Fund, day, close as traded the session before and on the day, as the store held them.
CHECKED = (
    ("XLK", date(2001, 1, 3), "14.75", "17.125"),
    ("GLD", date(2008, 9, 17), "76.79", "85.46"),
    ("IYR", date(2008, 12, 11), "36.81", "31.5"),
    ("QQQ", date(2000, 1, 7), "80.09375", "90.0"),
    ("QQQ", date(2000, 4, 17), "80.375", "89.625"),
    ("QQQ", date(2000, 5, 30), "77.75", "85.5625"),
    ("QQQ", date(2001, 1, 3), "53.4375", "62.4375"),
    ("QQQ", date(2001, 4, 18), "41.25", "45.54999923706055"),
)


def _bars(day: date, before: str, close: str) -> list[Bar]:
    """The session before and the day itself, each a bar of one price."""
    days = ((day - timedelta(1), Decimal(before)), (day, Decimal(close)))
    return [Bar(at, price, price, price, price, 100) for at, price in days]


def test_the_eight_checked_moves_are_read_as_true_by_the_command_rung() -> None:
    lines = {ln.symbol: ln for ln in universe.UNIVERSE if ln.venue == "US"}
    for fund, day, before, close in CHECKED:
        given = _bars(day, before, close)

        def door(_: Line, given: Sequence[Bar] = given) -> Sequence[Bar]:
            return given

        judge_rung_command.check(door, [lines[fund]])
        said = judge_rung_command.TRUE[fund]
        assert said == {str(day): float(given[1].close / given[0].close)}, (fund, day)


def test_a_recorded_close_is_the_same_close_in_the_archives_longer_form() -> None:
    gold = next(ln for ln in universe.UNIVERSE if (ln.symbol, ln.venue) == ("GLD", "US"))
    day = date(2008, 9, 17)
    assert moves(gold, _bars(day, "76.79000091552734", "85.45999908447266")) == ()
    assert moves(gold, _bars(day, "76.79", "85.56")) == (day,), "another close is not the record's"


def test_a_twin_with_dividends_in_carries_no_close_as_traded() -> None:
    twins = (*ADJUSTED, *universe.FUNDS_ADJUSTED, *universe.SHARES_ADJUSTED)
    assert {f"{fund}{TAG}" for fund in ("XLK", "GLD", "IYR", "QQQ")} <= {t.symbol for t in twins}
    assert [t.symbol for t in twins if t.real_moves] == []


def test_a_board_that_read_its_funds_whole_still_checks_the_record_on_the_closes_as_traded() -> (
    None
):
    gold = next(ln for ln in universe.FUNDS_ADJUSTED if ln.symbol == f"GLD{TAG}")
    day = date(2008, 9, 17)
    whole = {gold.symbol: _bars(day, "76.79", "85.46")}

    class Door:
        """The ladder's daily door: called, dividends in; `traded`, as traded."""

        def __call__(self, line: Line) -> Sequence[Bar]:
            return whole[line.symbol]

        def traded(self, line: Line) -> Sequence[Bar]:
            return {"GLD": whole[gold.symbol]}[line.symbol]

    judge_rung_command.check(judge_rung_command.Whole(whole, Door()), [gold])
    assert list(judge_rung_command.TRUE["GLD"]) == [str(day)]
    judge_rung_command.check(
        judge_rung_command.Whole(whole, lambda line: whole[line.symbol]), [gold]
    )
    assert (
        judge_rung_command.TRUE["GLD"] == {}
    ), "no close as traded to check: the day is asked about"
