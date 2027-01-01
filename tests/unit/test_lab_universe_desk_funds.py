"""The judge answers a London row in a plain fund the desk itself trades."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import venues
from desk.lines import LINES, POUND, TAG, Line
from desk.store import Bar
from lab import card_freeze, card_rows, judge_board, universe

ROW = """card = "trend/made-up.md"
card_sha256 = "abc"
lines = ["FUND"]
when = "every_close"
fill = "next_close"
prices = "with_dividends"
entry = "close_lowest_of"
exit = "close_highest_of"
stop = "no_stop"
filter = "no_filter"
params = { entry = { n = 3 }, exit = { n = 3 } }
[[cases]]
closes = [10, 9, 8, 9, 10, 11]
wants = [0, 0, 1, 0, 0, 0]
"""


class Door:
    """A made-up store that holds every line asked of it, as traded and with its dividends in."""

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol == "USBILL":
            days = tuple(date(year, month, 1) for year in (2021, 2022) for month in range(1, 13))
        else:
            days = venues.sessions(line.venue, date(2021, 1, 4), date(2022, 12, 30))
        price, step = (Decimal("1.25"), 0) if line == POUND else (Decimal(100), 1)
        closes = [price + step * (at % 7) for at in range(len(days))]
        return [Bar(day, c, c, c, c, 1000) for day, c in zip(days, closes, strict=True)]

    traded = __call__


def test_the_judge_answers_a_row_in_a_plain_london_fund_the_desk_trades(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each is found as a London fund, the desk's own line in every fact, and judged in pounds."""
    frozen = tmp_path / "frozen" / "rows.txt"
    frozen.parent.mkdir()
    for module in (card_rows, card_freeze):
        monkeypatch.setattr(module, "CARDS", tmp_path)
    monkeypatch.setattr(card_freeze, "FROZEN_ROWS", frozen)

    def take(*_: object, said: str, **__: object) -> tuple[str, ...]:
        return (said,)

    for fund in ("VUAG", "EQQQ"):
        (tmp_path / "held.toml").write_text(ROW.replace("FUND", fund), "utf-8")
        told = f'[rows]\nheld = "{card_freeze.mark("held")}"\n[confirmed]\nheld = "abc"\n'
        frozen.write_text(told, "utf-8")

        (said,) = judge_board.command(Door(), date(2026, 12, 30), only="held", take=take)
        assert said.startswith(f"; on {fund} from 2021-01-"), said
        assert "; in pounds, all of New" in said, said
        own = next(line for line in LINES if line.symbol == fund)
        assert [line for line in universe.UNIVERSE if line.symbol == fund] == [own]
        assert not any(line.symbol == fund + TAG for line in universe.UNIVERSE)
