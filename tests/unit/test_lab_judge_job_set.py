import inspect
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import history_bars, judge_job, judge_traded
from lab import judge_board as jb

DAY = date(2026, 12, 22)
JUDGED, HUNG, LACKING = "a rule judged", "a rule that hangs", "a rule not held"
ANSWER, LONDON = f"span yes{jb.FINAL}REFUSED", "; on its London lines 1.0%"
SAID = {HUNG: "hung, stopped after 600s and given no answer"}
Door = Callable[[Line], Sequence[Bar]]


class Planted:
    """A store, a board and a London figure that count what one start of the job asks of them."""

    def __init__(self) -> None:
        self.reads, self.tables = Counter[str](), list[Path]()

    def stored(self, line: Line) -> Sequence[Bar]:
        """One read of a fund from the store."""
        self.reads[line.symbol] += 1
        return []

    def reader(self, _home: Path, **_how: object) -> Door:
        """The store's door, as the job is handed it."""
        return self.stored

    def pounds(self, home: Path) -> dict[date, Decimal]:
        """One making of the pound table."""
        self.tables.append(home)
        return {}

    def board(self, door: Door, judged: date, **given: object) -> tuple[str, ...]:
        """The board's command for one name: it asks every fund, then says the name's one row."""
        only = str(given["only"])
        assert judged == DAY
        for fund in jb.funds():
            door(fund)
        if only == LACKING:
            raise jb.Refused(f"{only}: its bars are not held")
        return (f"{only}: {SAID.get(only, ANSWER)}",)

    def london(
        self, rows: Sequence[str], door: Door, pounds: Callable[[], dict[date, Decimal]]
    ) -> tuple[str, ...]:
        """The figure on the London lines: it asks the pound table and every fund again."""
        pounds()
        for fund in jb.funds():
            door(fund)
        return tuple(row + LONDON * (jb.FINAL in row) for row in rows)


def test_a_named_set_in_one_start_reads_each_fund_once_and_says_what_each_name_says_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Four names handed to the ladder job in one start: every fund is read from the store once
    and the pound table made once, however many names ask; each name's rows carry its figure on
    the London lines and are, in the order named, what separate starts say; a name the board
    stops as hung or refuses is its one row and the names after it are still judged."""
    assert (
        "names" in inspect.signature(judge_job.run).parameters
    ), "the ladder job takes no named list: each name is its own start"
    planted = Planted()
    monkeypatch.setattr(history_bars, "reader", planted.reader)
    monkeypatch.setattr(history_bars, "pounds", planted.pounds)
    monkeypatch.setattr(jb, "command", planted.board)
    monkeypatch.setattr(judge_traded, "beside", planted.london)
    names, alone = (JUDGED, HUNG, LACKING, JUDGED + " too"), tuple[str, ...]()
    for name in names:
        alone += judge_job.run(tmp_path, DAY, lambda: None, names=(name,), gate=lambda _: None)
    planted.reads.clear()
    planted.tables.clear()
    said = judge_job.run(tmp_path, DAY, lambda: None, names=names, gate=lambda _: None)
    assert said == alone, said
    assert said[:2] == (f"{JUDGED}: {ANSWER}{LONDON}", f"{HUNG}: {SAID[HUNG]}"), said
    assert said[2].startswith(f"{LACKING}: refused") and "not held" in said[2], said
    assert said[3:] == (f"{JUDGED} too: {ANSWER}{LONDON}",), said
    assert dict(planted.reads) == {fund.symbol: 1 for fund in jb.funds()}, planted.reads
    assert planted.tables == [tmp_path], planted.tables
