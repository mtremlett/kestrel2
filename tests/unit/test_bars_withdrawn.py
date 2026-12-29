"""A day withdrawn as untrue is not brought back by the same wrong price arriving again."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import bars
from desk.bars import Source
from desk.lines import Line
from desk.store import Bar

LINE = Line("IITU", "LSE", "GBP", 1)
PRICE = Decimal("5")


def test_a_withdrawn_day_the_archive_only_repeats_stays_withdrawn(tmp_path: Path) -> None:
    store = tmp_path / "bars.db"
    days = tuple(Bar(date(2015, 11, d), PRICE, PRICE, PRICE, PRICE, 100) for d in (18, 19, 20))
    first, second = days[0].day, days[1].day
    with bars.writing(store) as round_:
        round_.daily(LINE, days)
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(LINE, [], withdrawn=[first, second])
    with bars.writing(store) as round_:
        round_.daily(LINE, days)
    assert [b.day for b in bars.daily(store, LINE)] == [days[2].day]
    with bars.writing(store) as round_:
        round_.daily(LINE, [replace(days[0], close=Decimal("4.9"), low=Decimal("4.9"))])
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(LINE, [days[1]])
    assert [b.day for b in bars.daily(store, LINE)] == [b.day for b in days]
    other = replace(days[1], volume=7)
    with bars.writing(store, Source.IBKR) as round_:
        round_.daily(LINE, [], withdrawn=[second])
    with bars.writing(store) as round_:
        round_.daily(LINE, [other])  # the broker's own day: the archive's answer is not taken
    assert second not in {b.day for b in bars.daily(store, LINE)}
    with bars.writing(store) as round_:
        round_.daily(LINE, [other], over_broker=[second])
    assert other in bars.daily(store, LINE)
